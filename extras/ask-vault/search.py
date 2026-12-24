#!/usr/bin/env python3
"""
Retrieval core (pure).

`search()` is import-safe and side-effect-free: any in-repo tool (a diagnose helper, a docs lint
pass, a future tutor) can reuse it directly. It embeds the query, runs dense (cosine) + lexical
(BM25 + trigram) queries, fuses them with weighted RRF, scales by page authority, collapses same-page
chunks to one result (diversity), and applies the honesty gates — a no-hit is declared only when
NEITHER a semantic nor a lexical match clears its floor, so a strong proper-noun hit is never
suppressed by a dense-only floor.

WHAT THIS LAYER CANNOT DO, and why the skill's grounding discipline is not optional: retrieval
rejects questions from OUTSIDE the vault's world (they arrive carrying vocabulary the corpus has
never used). It does NOT reject a plausible-but-absent topic from INSIDE the project's world — such a
question is phrased in the vault's own vocabulary and its scores sit inside the normal positive range.
Measured on the reference corpus, and refuted as a retrieval problem: every shape-based separator
tried (score margin, page concentration, top-page mass) separated worse than absolute cosine, which
itself overlaps. The answer layer owns that case. See the /sup-ask skill, Phase 3.
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from corpus import PAGE_CARD_HEADING
from params import Chunk, DEFAULT_ROOT, load_params, store_path
from store import Store, WORD_RE


# ---------------------------------------------------------------- fusion

def _rrf(ranked_lists: List[tuple], rrf_k: int) -> Dict[int, float]:
    """Weighted Reciprocal Rank Fusion over (ranked_rowids, arm_weight) pairs.

    Plain RRF gives every arm one equal vote, which quietly breaks paraphrase queries: a natural-
    language question matches BOTH lexical arms on ordinary mid-frequency words, so a page with two
    mediocre lexical votes outscores the page the dense arm ranked #1. Measured on the reference
    corpus: correct pages sitting at dense rank 1 still fell out of the top 8. Weighting the arms
    lets the lexical arms keep doing the job they are good at — rescuing an exact proper noun or
    class name the dense arm misses — without letting common-word overlap outvote genuine semantic
    similarity. See params.arm_weights for the held-out calibration.
    """
    scores: Dict[int, float] = {}
    for lst, weight in ranked_lists:
        if not weight:
            continue
        for rank, rowid in enumerate(lst, start=1):
            scores[rowid] = scores.get(rowid, 0.0) + weight / (rrf_k + rank)
    return scores


@lru_cache(maxsize=4096)
def _weight_class(source_path: str, source_kind: str, ephemeral_re: str, anchors: tuple,
                  incident_prefixes: tuple) -> str:
    """Classify a page by ANSWER AUTHORITY (see params.fusion_weights for the rationale)."""
    if source_kind == "durable":
        return "durable_incident" if source_path.startswith(incident_prefixes) else "durable"
    parts = source_path.split("/")
    stem = parts[-1].rsplit(".", 1)[0]
    # test every segment, not just the filename: a `drafts/` directory marks its whole subtree
    if any(re.search(ephemeral_re, seg, re.IGNORECASE) for seg in parts[:-1] + [stem]):
        return "wip_ephemeral"
    return "wip_anchor" if stem in anchors else "wip"


def _page_weight(chunk: Chunk, params: dict) -> float:
    weights = params["fusion_weights"]
    cls = _weight_class(chunk["source_path"], chunk["source_kind"],
                        params["wip_ephemeral_pattern"], tuple(params["wip_anchor_names"]),
                        tuple(params.get("incident_path_prefixes", [])))
    return weights.get(cls, 1.0)


def _content_terms(query: str, stopwords: frozenset) -> List[str]:
    seen, out = set(), []
    for w in WORD_RE.findall(query):
        lw = w.lower()
        if len(lw) >= 3 and lw not in stopwords and lw not in seen:
            seen.add(lw)
            out.append(lw)
    return out


def _unseen_gate_rejects(conn, query: str, best_dense: float, params: dict) -> bool:
    """True when the query is off-domain by BOTH signals: mediocre semantic match AND several
    content words the corpus has never used. Returns False for short/identifier queries, which
    have too few content words for the count to mean anything."""
    if best_dense >= params["unseen_gate_cosine"]:
        return False
    terms = _content_terms(query, frozenset(params["unseen_gate_stopwords"].split()))
    if len(terms) < params["unseen_gate_min_query_terms"]:
        return False
    need = params["unseen_gate_min_terms"]
    unseen = Store.unseen_terms(conn, terms)
    if len(unseen) >= need:
        return True
    # A never-seen word plus a word found on only one page also counts (see
    # params.unseen_gate_rare_max_pages). Without a never-seen word, rare words alone never reject.
    max_pages = params.get("unseen_gate_rare_max_pages", 0)
    if not unseen or max_pages <= 0:
        return False
    rare = Store.rare_terms(conn, [t for t in terms if t not in unseen], max_pages)
    return len(unseen) + len(rare) >= need


def _area_matches(chunk_area: str, wanted: str) -> bool:
    """Flexible `--area` scoping: exact ("wiki/auth"), bare last segment ("auth"), or a suffix."""
    return (chunk_area == wanted
            or chunk_area.split("/")[-1] == wanted
            or chunk_area.endswith("/" + wanted))


def search(query: str, *, k: Optional[int] = None, area: Optional[str] = None,
           lang: Optional[str] = None, root: Path = DEFAULT_ROOT, store: Optional[Store] = None,
           embed_fn=None, params: Optional[dict] = None) -> List[Chunk]:
    params = params or load_params(root)
    k = k or params["top_k_default"]
    store = store or Store(store_path(root))
    embedder = embed_fn or _default_embedder(params)

    conn = store.connect_ro()
    try:
        meta = Store.read_meta(conn)
        if meta.get("embedding_model") != embedder.name or meta.get("embedding_dim") != embedder.dim:
            from params import cli_hint
            raise RuntimeError(
                f"index was built with {meta.get('embedding_model')}/{meta.get('embedding_dim')}d but "
                f"the query embedder is {embedder.name}/{embedder.dim}d — rebuild: "
                f"{cli_hint('index.py')} build")
        if meta.get("query_prefix") not in (None, params["query_prefix"]):
            from params import note
            note(f"WARNING: query prefix drift (store {meta.get('query_prefix')!r} vs params "
                 f"{params['query_prefix']!r}); ranking may degrade — rebuild to be safe")

        qvec = embedder.encode_queries([query])[0]
        dense = Store.dense_query(conn, qvec, params["dense_top_n"])          # [(rowid, sim)] best-first
        bm25 = store.bm25_query(conn, query, params["fts_top_n"])             # [(rowid, score)] best-first
        trig = store.trigram_query(conn, query, params["fts_top_n"])

        dense_sim = {rid: sim for rid, sim in dense}
        best_dense = max((s for _, s in dense), default=-1.0)
        # Honesty gate 1 (semantic + lexical corroboration): declare a no-hit when the semantic floor
        # is unmet AND no lexical hit is CORROBORATED — a BM25 top hit whose OWN dense similarity
        # clears the corroboration floor. This rescues a proper-noun / class-name match to a
        # relevant-but-dense-weak page while rejecting a spurious common-word match to a topically
        # unrelated page. Only BM25 word-overlap is consulted (the trigram arm is too eager for an
        # honesty decision, though it still ranks).
        corroborated = any(dense_sim.get(rid, -1.0) >= params["lexical_corroboration_floor"]
                           for rid, _ in bm25[:params["lexical_corroborate_top"]])
        if best_dense < params["score_floor"] and not corroborated:
            return []
        # Honesty gate 2, ORTHOGONAL to the embedding: an unremarkable cosine AND several content
        # words the corpus has never used at all. See params.unseen_gate_* for why both arms are
        # required — this is what makes a recall-first floor affordable.
        if _unseen_gate_rejects(conn, query, best_dense, params):
            return []

        arms = params["arm_weights"]
        fused = _rrf([([r for r, _ in dense], arms["dense"]),
                      ([r for r, _ in bm25], arms["bm25"]),
                      ([r for r, _ in trig], arms["trigram"])], params["rrf_k"])
        chunks = Store.fetch_chunks(conn, list(fused.keys()))
    finally:
        conn.close()

    # scale each fused score by its page's answer authority (durable system page > dated handoff)
    for rowid in fused:
        fused[rowid] *= _page_weight(chunks[rowid], params)

    # deterministic order: weighted rrf desc, then dense sim desc, then chunk_id
    order = sorted(fused, key=lambda r: (-fused[r], -dense_sim.get(r, -1.0), chunks[r]["chunk_id"]))

    # First pass: collect the surviving rowids per page, in fused order.
    per_page: Dict[str, List[int]] = {}
    page_order: List[str] = []
    for rowid in order:
        ch = chunks[rowid]
        if area and not _area_matches(ch["area"], area):
            continue
        if lang and ch["lang"] != lang:
            continue
        did = ch["doc_id"]
        if did not in per_page:
            per_page[did] = []
            page_order.append(did)
        per_page[did].append(rowid)

    results: List[Chunk] = []
    for did in page_order[:k]:                        # one result per page (diversity)
        rows = per_page[did]
        best = rows[0]
        # A page card is a ROUTER, not a payload: it is a synthetic title/tags/outline summary, so
        # returning it as the page's excerpt would hand the answer layer a table of contents instead
        # of the substance. When a card wins the page, swap in that page's best-ranked REAL chunk;
        # keep the card only if nothing else from the page ranked at all.
        matched_via = None
        if chunks[best]["heading_path"] == PAGE_CARD_HEADING:
            content = next((r for r in rows if chunks[r]["heading_path"] != PAGE_CARD_HEADING), None)
            matched_via = "page_card"
            if content is not None:
                best = content
        ch = chunks[best]
        ch["rrf_score"] = round(fused[rows[0]], 6)    # the page's rank is what the card earned it
        ch["dense_cosine"] = round(dense_sim[best], 6) if best in dense_sim else None
        if matched_via:
            ch["matched_via"] = matched_via
        results.append(ch)

    for i, ch in enumerate(results, start=1):
        ch["rank"] = i
    return results


def _default_embedder(params):
    from embed import get_embedder
    return get_embedder(params)
