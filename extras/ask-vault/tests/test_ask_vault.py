#!/usr/bin/env python3
"""
Fast unit tests for Ask-Your-Vault. They inject FakeEmbedder, so the whole suite runs WITHOUT a GPU
or the ~2 GB e5 download: chunking, page cards, fusion, page-dedup, the honesty gates, and the
incremental-update delta are all exercised deterministically against the REAL code paths.

Real-model retrieval quality is a separate, corpus-specific concern — that is `eval.py` over a built
index with your own gold.jsonl.

Run (from the vault root, after copying the tree into place):
    python -m unittest discover -s Tools/ask_vault/tests

Or, against the template's extras package before copying it anywhere:
    python -m unittest discover -s extras/ask-vault/tests

Do not pass `-t`: discovery imports the start dir relative to the top-level dir, and the modules
under test are put on sys.path explicitly below (the package dir is not an importable package name).
"""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from params import DEFAULT_PARAMS, Chunk, cli_hint, reconfigure_stdio  # noqa: E402
from embed import FakeEmbedder  # noqa: E402
from corpus import (PAGE_CARD_HEADING, chunk_corpus, chunk_page, extract_timecodes,  # noqa: E402
                    iter_source_files)
from store import Store  # noqa: E402
from search import _weight_class, search  # noqa: E402
from index import _compat_problems, apply_build, apply_update  # noqa: E402

reconfigure_stdio()
FAKE = FakeEmbedder(dim=64)


def _params(**over):
    # page cards OFF by default here: most tests assert on SECTION chunking, and the card is a
    # separate synthetic unit with its own tests (TestPageCard opts back in).
    return {**DEFAULT_PARAMS, "page_card": False, **over}


def _write(dirpath, name, text):
    p = Path(dirpath) / name
    p.write_text(text, encoding="utf-8")
    return p


def _write_at(root, relpath, text):
    p = Path(root) / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _mk(cid, text, *, doc=None, source=None, area="wiki/test", module="test", kind="durable"):
    src = source or f"wiki/test/{cid}.md"
    return Chunk(chunk_id=cid, source_path=src, source_kind=kind, area=area, module=module,
                 doc_id=doc or src[:-3], heading_path="H", lang="en", timecodes=[],
                 content_hash=cid + "h", text=text, token_count=len(text.split()))


def _build(tmp, chunks):
    vecs = FAKE.encode_passages([c["text"] for c in chunks])
    st = Store(Path(tmp) / "idx.sqlite")
    meta = {"fts_tokenizer": DEFAULT_PARAMS["fts_tokenizer"], "embedding_model": FAKE.name,
            "embedding_dim": FAKE.dim, "query_prefix": DEFAULT_PARAMS["query_prefix"]}
    st.build(chunks, vecs, meta, dim=FAKE.dim)
    return st


class TestChunking(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = Path(self.tmp)

    def test_sections_split_and_heading_path(self):
        p = _write(self.tmp, "01-x.md",
                   "---\ntype: concept\n---\n# Page\n\nnav preamble dropped\n\n"
                   "## Alpha\nfirst section body here\n\n### Beta\nnested body under alpha\n")
        chunks = chunk_page(p, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        hps = [c["heading_path"] for c in chunks]
        self.assertEqual(hps, ["Page > Alpha", "Page > Alpha > Beta"])
        # the pre-heading nav preamble is dropped
        self.assertFalse(any("preamble" in c["text"] for c in chunks))

    def test_oversized_section_splits_with_heading_prepend(self):
        body = " ".join(f"w{i}" for i in range(40))
        p = _write(self.tmp, "big.md", f"# Page\n\n## Big\n{body}\n")
        chunks = chunk_page(p, self.root, FAKE.count_tokens,
                            _params(max_chunk_tokens=10, min_chunk_tokens=1))
        self.assertGreater(len(chunks), 1)
        self.assertTrue(chunks[1]["text"].startswith("Page > Page > Big")
                        or chunks[1]["text"].startswith("Page > Big"))
        for c in chunks:
            self.assertLessEqual(c["token_count"], 10 + 6)  # slack for the prepended heading

    def test_tiny_section_merges_upward(self):
        p = _write(self.tmp, "m.md", "# P\n\n## Real\n" + " ".join(["word"] * 20) + "\n\n## Tiny\nx\n")
        chunks = chunk_page(p, self.root, FAKE.count_tokens,
                            _params(min_chunk_tokens=5, max_chunk_tokens=999))
        self.assertEqual(len(chunks), 1)
        self.assertIn("Tiny", chunks[0]["text"])

    def test_bom_and_all_frontmatter(self):
        p = _write(self.tmp, "bom.md", "﻿---\ntype: concept\n---\n# Only title\n")
        self.assertEqual(chunk_page(p, self.root, FAKE.count_tokens, _params()), [])
        p2 = _write(self.tmp, "bom2.md", "﻿# P\n\n## S\nsome plain english body here\n")
        chunks = chunk_page(p2, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        self.assertTrue(chunks and "﻿" not in chunks[0]["text"])

    def test_content_hash_stable(self):
        p = _write(self.tmp, "h.md", "# P\n\n## S\nstable body content\n")
        a = chunk_page(p, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        b = chunk_page(p, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        self.assertEqual(a[0]["content_hash"], b[0]["content_hash"])
        self.assertEqual(a[0]["chunk_id"], b[0]["chunk_id"])

    def test_source_kind_area_doc_id(self):
        w = _write_at(self.root, "wiki/auth/sessions.md", "# Sessions\n\n## Setup\nsession body text\n")
        d = _write_at(self.root, "docs/tasks/foo/design.md", "# Foo\n\n## Plan\nworking doc body here\n")
        wc = chunk_page(w, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        dc = chunk_page(d, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        self.assertEqual(wc[0]["source_kind"], "durable")
        self.assertEqual(wc[0]["area"], "wiki/auth")
        self.assertEqual(wc[0]["doc_id"], "wiki/auth/sessions")
        self.assertEqual(dc[0]["source_kind"], "wip")
        self.assertEqual(dc[0]["area"], "docs/foo")
        self.assertEqual(dc[0]["lang"], "en")

    def test_exclude_path_prefixes(self):
        # the tool must not index its own working docs: they quote out-of-corpus probe strings
        # verbatim, which manufactures coverage for the very queries that prove there is none
        _write_at(self.root, "wiki/auth/keep.md", "# Keep\n\n## S\nauth body text that is retained\n")
        _write_at(self.root, "docs/tasks/ask-vault/notes.md",
                  "# Notes\n\n## S\nthe sourdough probe returned zero results as intended\n")
        p = _params(include_globs=["wiki/**/*.md", "docs/**/*.md"],
                    exclude_path_prefixes=["docs/tasks/ask-vault/"])
        got = [f.name for f in iter_source_files(self.root, p)]
        self.assertIn("keep.md", got)
        self.assertNotIn("notes.md", got)

    def test_non_utf8_page_is_skipped_not_fatal(self):
        # one non-UTF-8 page must not abort the whole update; it is skipped by name
        _write_at(self.root, "wiki/net/good.md", "# Good\n\n## S\nnet body text that is retained\n")
        bad = Path(self.root) / "docs/tasks/x/bad.md"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_bytes(b"# Bad\n\n## S\nage 30\xe9\xba40 body text\n")
        p = _params(include_globs=["wiki/**/*.md", "docs/**/*.md"], min_chunk_tokens=1)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            chunks = chunk_corpus(self.root, FAKE.count_tokens, p)
        sources = {c["source_path"] for c in chunks}
        self.assertIn("wiki/net/good.md", sources)
        self.assertNotIn("docs/tasks/x/bad.md", sources)
        self.assertIn("skipped docs/tasks/x/bad.md: not UTF-8", err.getvalue())

    def test_timecodes(self):
        self.assertEqual(extract_timecodes("slide [0:46] and [1:02:03] here"), ["0:46", "1:02:03"])
        self.assertEqual(extract_timecodes("no codes"), [])


class TestGenericKnobs(unittest.TestCase):
    """The seams that make this tree portable across vaults. A project whose durable knowledge does
    not live in `wiki/` must be able to say so in params.py, not by editing code."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = Path(self.tmp)

    def test_durable_roots_is_configurable(self):
        p = _write_at(self.root, "kb/auth/sessions.md", "# S\n\n## Body\na durable page in kb/\n")
        default = chunk_page(p, self.root, FAKE.count_tokens, _params(min_chunk_tokens=1))
        self.assertEqual(default[0]["source_kind"], "wip")      # kb/ is not durable by default
        retuned = chunk_page(p, self.root, FAKE.count_tokens,
                             _params(min_chunk_tokens=1, durable_roots=["kb"]))
        self.assertEqual(retuned[0]["source_kind"], "durable")

    def test_incident_prefixes_are_configurable(self):
        eph, anchors = DEFAULT_PARAMS["wip_ephemeral_pattern"], ("design", "README")
        self.assertEqual(_weight_class("wiki/debug/x.md", "durable", eph, anchors, ("wiki/debug/",)),
                         "durable_incident")
        # retuned to a different layout: the old prefix stops being special, the new one starts
        self.assertEqual(_weight_class("wiki/debug/x.md", "durable", eph, anchors, ("kb/incidents/",)),
                         "durable")
        self.assertEqual(_weight_class("kb/incidents/x.md", "durable", eph, anchors, ("kb/incidents/",)),
                         "durable_incident")
        # and an empty tuple disables incident down-weighting entirely (str.startswith(()) is False)
        self.assertEqual(_weight_class("wiki/debug/x.md", "durable", eph, anchors, ()), "durable")

    def test_ephemeral_pattern_matches_any_path_segment(self):
        eph, anchors = DEFAULT_PARAMS["wip_ephemeral_pattern"], ("design", "README")
        # a drafts/ DIRECTORY marks its whole subtree, not just a -draft filename suffix
        self.assertEqual(_weight_class("docs/tasks/x/drafts/post.md", "wip", eph, anchors, ()),
                         "wip_ephemeral")
        self.assertEqual(_weight_class("docs/tasks/x/2026-07-20-handoff.md", "wip", eph, anchors, ()),
                         "wip_ephemeral")
        self.assertEqual(_weight_class("docs/tasks/x/design.md", "wip", eph, anchors, ()),
                         "wip_anchor")
        self.assertEqual(_weight_class("docs/tasks/x/contract.md", "wip", eph, anchors, ()), "wip")

    def test_cli_hint_names_this_trees_actual_location(self):
        # error messages and JSON `action` fields must name where the tree really is — the enable
        # guide lets a project put it under Tools/ or scripts/, and a hard-coded path would lie
        hint = cli_hint("index.py")
        self.assertTrue(hint.startswith("python "))
        self.assertTrue(hint.endswith("index.py"))
        self.assertIn("ask", hint.lower())          # the package dir is part of the path


class TestPageCard(unittest.TestCase):
    """The synthetic whole-page chunk: title + tags + outline + lead paragraph."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = Path(self.tmp)

    PAGE = ("---\ntype: system\ntitle: \"Request Retry Policy\"\n"
            "tags: [retries, backoff, resilience]\nstatus: active\n---\n"
            "# Request Retry Policy\n\n"
            "Source: `.raw/Infra/Retries.md`\n\n"
            "Failed calls are retried on an exponential schedule with jitter instead of a fixed delay.\n\n"
            "## Key Benefits\nbounded tail latency and no synchronized retry storms across clients\n")

    def _card(self, text=None, **over):
        p = _write(self.tmp, "rp.md", text if text is not None else self.PAGE)
        chunks = chunk_page(p, self.root, FAKE.count_tokens,
                            _params(**{"page_card": True, "min_chunk_tokens": 1, **over}))
        return (chunks[0] if chunks else None), chunks

    def test_card_carries_frontmatter_title_tags_outline_and_lead(self):
        card, chunks = self._card()
        self.assertEqual(card["heading_path"], PAGE_CARD_HEADING)
        # the tags are the whole point: they are the bridge from a plain-language question to a
        # jargon-titled page, and they exist ONLY in the frontmatter the chunker strips
        self.assertIn("backoff", card["text"])
        self.assertIn("Request Retry Policy", card["text"])
        self.assertIn("Key Benefits", card["text"])                # outline
        self.assertIn("exponential schedule", card["text"])        # lead paragraph
        self.assertEqual(sum(1 for c in chunks if c["heading_path"] == PAGE_CARD_HEADING), 1)

    def test_lead_skips_backlink_furniture(self):
        # `Source:` / `Navigation:` lines sit under the H1 in many vaults, sometimes BEFORE the real
        # thesis — a card embedding a breadcrumb instead of the thesis is worse than no card
        card, _ = self._card()
        self.assertNotIn(".raw/", card["text"])
        nav = self.PAGE.replace("Source: `.raw/Infra/Retries.md`",
                                "Navigation: [[_index]] | [[overview]]")
        card2, _ = self._card(nav)
        self.assertNotIn("_index", card2["text"])

    def test_card_respects_token_cap(self):
        card, _ = self._card(max_chunk_tokens=12)
        self.assertLessEqual(card["token_count"], 12)

    def test_no_card_without_substance(self):
        p = _write(self.tmp, "bare.md", "# Only title\n")
        self.assertEqual(chunk_page(p, self.root, FAKE.count_tokens, _params(page_card=True)), [])

    def test_card_disabled_by_param(self):
        _, chunks = self._card(page_card=False)
        self.assertTrue(all(c["heading_path"] != PAGE_CARD_HEADING for c in chunks))

    def test_card_routes_but_does_not_become_the_payload(self):
        # A card that wins its page must hand back that page's best REAL chunk: the caller needs
        # substance, not the table of contents that got them there.
        with tempfile.TemporaryDirectory() as tmp:
            card = _mk("card", "Audit Log\nTopics: retention, compliance",
                       source="wiki/a/audit.md", doc="wiki/a/audit")
            card["heading_path"] = PAGE_CARD_HEADING
            body = _mk("body", "## Retention\nentries are pruned after ninety days by the sweeper",
                       source="wiki/a/audit.md", doc="wiki/a/audit")
            res = search("Audit Log Topics", root=Path(tmp), store=_build(tmp, [card, body]),
                         embed_fn=FAKE, params=_params(score_floor=-1.0))
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0]["chunk_id"], "body")
            self.assertEqual(res[0]["matched_via"], "page_card")

    def test_card_is_kept_when_it_is_the_pages_only_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = _mk("card", "Audit Log\nTopics: retention compliance",
                       source="wiki/a/audit.md", doc="wiki/a/audit")
            card["heading_path"] = PAGE_CARD_HEADING
            other = _mk("other", "## Unrelated\nnothing in common at all", source="wiki/b/x.md",
                        doc="wiki/b/x")
            res = search("retention compliance", root=Path(tmp), store=_build(tmp, [card, other]),
                         embed_fn=FAKE, params=_params(score_floor=-1.0))
            self.assertEqual(res[0]["chunk_id"], "card")


class CountingEmbedder:
    """Wraps FakeEmbedder and records every text actually sent for passage embedding — the thing an
    incremental update is supposed to keep small."""

    def __init__(self, inner):
        self.inner, self.name, self.dim = inner, inner.name, inner.dim
        self.embedded = []

    def encode_passages(self, texts):
        self.embedded.extend(texts)
        return self.inner.encode_passages(texts)

    def encode_queries(self, texts):
        return self.inner.encode_queries(texts)

    def count_tokens(self, text):
        return self.inner.count_tokens(text)


class TestIncrementalUpdate(unittest.TestCase):
    """`index.py update`: embed only what moved, and leave the store equivalent to a full rebuild in
    everything retrieval depends on — including the FTS vocabulary the honesty gate reads."""

    PAGE_A = ("---\ntitle: Alpha Page\ntags: [alpha]\n---\n# Alpha Page\n\n"
              "## Alpha Section\nthe alphaonly marker sits in this body text\n")
    PAGE_B = ("---\ntitle: Beta Page\ntags: [beta]\n---\n# Beta Page\n\n"
              "## Beta Section\nthe betaonly marker sits in this other body text\n")

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = Path(self.tmp)
        self.p = _params(page_card=True, min_chunk_tokens=1,
                         embedding_model=FAKE.name, embedding_dim=FAKE.dim)
        _write_at(self.root, "wiki/x/a.md", self.PAGE_A)
        _write_at(self.root, "wiki/x/b.md", self.PAGE_B)
        self.st = Store(self.root / "idx.sqlite")
        self.emb = CountingEmbedder(FAKE)
        apply_build(self.root, self.st, self.emb, self.p)
        self.emb.embedded.clear()

    def _rows(self):
        conn = self.st.connect_ro()
        try:
            return {t: conn.execute(f"SELECT COUNT(*) n FROM {t}").fetchone()["n"]
                    for t in ("chunks", "vec_chunks", "fts_chunks", "trigram_chunks")}
        finally:
            conn.close()

    def _unseen(self, *terms):
        conn = self.st.connect_ro()
        try:
            return Store.unseen_terms(conn, list(terms))
        finally:
            conn.close()

    def test_edit_one_page_reembeds_only_that_page(self):
        _write_at(self.root, "wiki/x/a.md",
                  self.PAGE_A.replace("sits in this body text", "was rewritten entirely"))
        out = apply_update(self.root, self.st, self.emb, self.p)
        self.assertGreaterEqual(out["delta"]["changed"], 1)
        self.assertGreater(out["skipped_unchanged"], 0)
        self.assertLess(out["embedded"], out["chunks"])
        # the untouched page paid nothing: none of its text was handed to the embedder
        self.assertFalse([t for t in self.emb.embedded if "betaonly" in t])
        self.assertTrue([t for t in self.emb.embedded if "rewritten" in t])

    def test_noop_update_embeds_nothing_but_still_refreshes_meta(self):
        # a touched-but-unedited file must clear staleness, or every session re-triggers a refresh
        conn = self.st.connect_ro()
        try:
            before = Store.read_meta(conn)["built_at"]
        finally:
            conn.close()
        out = apply_update(self.root, self.st, self.emb, self.p)
        self.assertEqual(out["embedded"], 0)
        self.assertEqual(self.emb.embedded, [])
        self.assertEqual(out["delta"], {"added": 0, "changed": 0, "removed": 0})
        conn = self.st.connect_ro()
        try:
            self.assertNotEqual(Store.read_meta(conn)["built_at"], before)
        finally:
            conn.close()

    def test_vocabulary_tracks_added_and_removed_pages(self):
        """The honesty gate's corpus vocabulary IS the FTS index, so it must move with the delta in
        BOTH directions — a word that enters must stop reading as never-seen, and a word whose only
        page was deleted must go back to never-seen. Drift here silently changes what the tool is
        willing to claim it covers."""
        self.assertEqual(self._unseen("photosynthesis"), ["photosynthesis"])

        _write_at(self.root, "wiki/x/c.md",
                  "# Chlorophyll\n\n## Notes\nphotosynthesis is discussed at length in this page\n")
        apply_update(self.root, self.st, self.emb, self.p)
        self.assertEqual(self._unseen("photosynthesis"), [])

        (self.root / "wiki" / "x" / "c.md").unlink()
        out = apply_update(self.root, self.st, self.emb, self.p)
        self.assertGreater(out["delta"]["removed"], 0)
        self.assertEqual(self._unseen("photosynthesis"), ["photosynthesis"])
        # and the deleted page is genuinely gone from retrieval, not merely unindexed lexically
        res = search("photosynthesis chlorophyll", root=self.root, store=self.st, embed_fn=FAKE,
                     params={**self.p, "score_floor": -1.0, "lexical_corroboration_floor": -1.0})
        self.assertFalse([r for r in res if r["source_path"].endswith("c.md")])

    def test_all_four_tables_stay_in_step(self):
        _write_at(self.root, "wiki/x/c.md", "# New\n\n## S\na brand new page arrives in the corpus\n")
        _write_at(self.root, "wiki/x/a.md", self.PAGE_A.replace("body text", "edited text"))
        (self.root / "wiki" / "x" / "b.md").unlink()
        apply_update(self.root, self.st, self.emb, self.p)
        rows = self._rows()
        self.assertEqual(len(set(rows.values())), 1, f"tables out of step: {rows}")
        conn = self.st.connect_ro()
        try:
            paths = {r["source_path"] for r in conn.execute("SELECT source_path FROM chunks")}
            self.assertEqual(paths, {"wiki/x/a.md", "wiki/x/c.md"})
            self.assertEqual(len(Store.all_hashes(conn)), rows["chunks"])
        finally:
            conn.close()

    def test_update_matches_a_full_rebuild(self):
        """The real invariant: an updated store and a rebuilt-from-scratch store must be the same
        index. If they can diverge, every incremental refresh is a slow-motion corruption."""
        _write_at(self.root, "wiki/x/c.md", "# New\n\n## S\na brand new page arrives in the corpus\n")
        _write_at(self.root, "wiki/x/a.md", self.PAGE_A.replace("body text", "edited text"))
        (self.root / "wiki" / "x" / "b.md").unlink()
        apply_update(self.root, self.st, self.emb, self.p)

        fresh = Store(self.root / "fresh.sqlite")
        apply_build(self.root, fresh, CountingEmbedder(FAKE), self.p)

        def content(store):
            """chunk_id -> (content_hash, embedding bytes), keyed by identity not rowid: an update
            never recycles rowids, so the two stores agree on content while numbering it differently."""
            conn = store.connect_ro()
            try:
                return {r["chunk_id"]: (r["content_hash"], bytes(r["embedding"]))
                        for r in conn.execute(
                            "SELECT c.chunk_id, c.content_hash, v.embedding FROM chunks c "
                            "JOIN vec_chunks v ON v.rowid = c.rowid")}
            finally:
                conn.close()

        self.assertEqual(content(self.st), content(fresh))

    def test_incompatible_store_is_refused_not_updated(self):
        conn = self.st.connect_ro()
        try:
            meta = Store.read_meta(conn)
        finally:
            conn.close()
        self.assertEqual(_compat_problems(meta, self.p), [])
        # a different embedding model makes the stored vectors incomparable -> full rebuild only
        self.assertTrue(_compat_problems(meta, {**self.p, "embedding_model": "other-model"}))
        self.assertTrue(_compat_problems(meta, {**self.p, "max_chunk_tokens": 99}))


class TestEmbedder(unittest.TestCase):
    def test_query_passage_prefixes_differ(self):
        # omitting the asymmetric query:/passage: prefixes silently degrades e5; this guards it
        q = FAKE.encode_queries(["reserve fund"])[0]
        p = FAKE.encode_passages(["reserve fund"])[0]
        self.assertFalse(np.allclose(q, p))


class TestStore(unittest.TestCase):
    def test_roundtrip_and_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("c0", "## Reserve fund\nkeep three to six months of expenses"),
                      _mk("c1", "## ETF and REIT\nan ETF is a fund, a REIT is real estate")]
            st = _build(tmp, chunks)
            conn = st.connect_ro()
            try:
                ident = FAKE.encode_passages([chunks[0]["text"]])[0]
                dense = Store.dense_query(conn, ident, 2)
                self.assertEqual(dense[0][0], 1)                 # identical vector ranks first
                self.assertAlmostEqual(dense[0][1], 1.0, places=3)  # cosine sim ~ 1.0
                self.assertEqual(st.bm25_query(conn, "ETF", 2)[0][0], 2)
                self.assertTrue(st.trigram_query(conn, "reserve", 2))
                self.assertEqual(set(Store.all_hashes(conn)), {"c0", "c1"})
            finally:
                conn.close()


class TestSearch(unittest.TestCase):
    def test_determinism_and_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("c0", "## alpha\nbeta gamma delta"), _mk("c1", "## epsilon\nzeta eta")]
            st = _build(tmp, chunks)
            p = _params(score_floor=-1.0)     # permissive: everything returns
            r1 = search("beta gamma", root=Path(tmp), store=st, embed_fn=FAKE, params=p)
            r2 = search("beta gamma", root=Path(tmp), store=st, embed_fn=FAKE, params=p)
            self.assertEqual([c["chunk_id"] for c in r1], [c["chunk_id"] for c in r2])
            self.assertTrue(all("rank" in c and "rrf_score" in c for c in r1))
            # an out-of-corpus query with a high dense floor and no lexical overlap -> empty
            empty = search("zzz nonexistent qqq", root=Path(tmp), store=st, embed_fn=FAKE,
                           params=_params(score_floor=0.99))
            self.assertEqual(empty, [])

    def test_lexical_rescue(self):
        # dense floor unmet, but an exact lexical (proper-noun / class-name) hit must NOT be suppressed
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("c0", "## Retries\nRetryPolicyResolver drives the backoff override"),
                      _mk("c1", "## Other\nsomething entirely unrelated here")]
            st = _build(tmp, chunks)
            # dense floor unmet; the class-name's own chunk corroborates the lexical hit (fake cosines
            # are low, so the corroboration floor is set for the fake embedder here)
            res = search("RetryPolicyResolver", root=Path(tmp), store=st, embed_fn=FAKE,
                         params=_params(score_floor=0.99, lexical_corroboration_floor=0.15))
            self.assertTrue(res)
            self.assertEqual(res[0]["source_path"], chunks[0]["source_path"])

    def test_page_dedup(self):
        # two chunks of the SAME page share a doc_id -> collapse to the best-ranked one (diversity)
        with tempfile.TemporaryDirectory() as tmp:
            a = _mk("a", "## Intro\nbackoff override alpha", source="wiki/infra/retry.md",
                    doc="wiki/infra/retry")
            b = _mk("b", "## More\nbackoff override beta", source="wiki/infra/retry.md",
                    doc="wiki/infra/retry")
            res = search("backoff override", root=Path(tmp), store=_build(tmp, [a, b]),
                         embed_fn=FAKE, params=_params(score_floor=-1.0))
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0]["source_path"], "wiki/infra/retry.md")
        # two DIFFERENT pages (unique doc_ids) both survive -> dedup never over-collapses
        with tempfile.TemporaryDirectory() as tmp:
            c = _mk("c", "## One\nbackoff override alpha", source="wiki/infra/one.md",
                    doc="wiki/infra/one")
            d = _mk("d", "## Two\nbackoff override beta", source="wiki/infra/two.md",
                    doc="wiki/infra/two")
            res = search("backoff override", root=Path(tmp), store=_build(tmp, [c, d]),
                         embed_fn=FAKE, params=_params(score_floor=-1.0))
            self.assertEqual(len(res), 2)

    def test_unseen_vocabulary_gate(self):
        # the second, orthogonal honesty arm: an off-domain question brings words the corpus has
        # never used. Both arms are required — mediocre cosine ALONE is just a hard question.
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("c0", "## Retries\nthe backoff override drives request scheduling"),
                      _mk("c1", "## Queues\nconsumer budget for the ingest workers")]
            st = _build(tmp, chunks)
            p = _params(score_floor=-1.0, lexical_corroboration_floor=-1.0,
                        unseen_gate_cosine=1.1,          # cosine arm always "unremarkable"
                        unseen_gate_min_terms=2, unseen_gate_min_query_terms=4)
            # every content word is foreign to the corpus -> rejected
            self.assertEqual(
                search("sourdough loaf overnight ferment", root=Path(tmp), store=st,
                       embed_fn=FAKE, params=p), [])
            # words the corpus actually uses -> never rejected by this gate
            self.assertTrue(search("backoff override ingest workers", root=Path(tmp), store=st,
                                   embed_fn=FAKE, params=p))
            # a strong cosine disarms the gate even with foreign words present
            p_hi = {**p, "unseen_gate_cosine": -1.0}
            self.assertTrue(search("sourdough loaf overnight ferment", root=Path(tmp), store=st,
                                   embed_fn=FAKE, params=p_hi))
            # short identifier lookups are exempt (too few content words to judge)
            p_short = {**p, "unseen_gate_min_query_terms": 10}
            self.assertTrue(search("sourdough loaf overnight ferment", root=Path(tmp), store=st,
                                   embed_fn=FAKE, params=p_short))

    def test_authority_weighting_prefers_durable_over_ephemeral(self):
        # same topic, two pages: the durable wiki page must outrank a dated handoff that mentions it
        with tempfile.TemporaryDirectory() as tmp:
            durable = _mk("dur", "## Backoff\nthe retry backoff schedule is exponential with jitter",
                          source="wiki/infra/retries.md", doc="wiki/infra/retries", kind="durable",
                          area="wiki/infra")
            handoff = _mk("eph", "## Backoff\nthe retry backoff schedule is exponential with jitter",
                          source="docs/tasks/x/2026-07-20-handoff.md",
                          doc="docs/tasks/x/2026-07-20-handoff", kind="wip", area="docs/x")
            res = search("retry backoff schedule", root=Path(tmp),
                         store=_build(tmp, [durable, handoff]), embed_fn=FAKE,
                         params=_params(score_floor=-1.0))
            self.assertEqual(res[0]["source_path"], "wiki/infra/retries.md")

    def test_rare_word_counts_only_beside_a_never_seen_word(self):
        # An identifier (`OutBack` easing) puts "outback" on one page, and an off-domain car question
        # falls to one never-seen word. A single-page word counts toward the gate, but only next to a
        # never-seen word: a question made of real single-page identifiers must pass.
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("c0", "## Tween\nring scale uses the OutBack easing curve with timing",
                          source="wiki/test/tween.md"),
                      _mk("c1", "## Belt\nthe conveyor belt timing for the job queue",
                          source="wiki/test/belt.md")]
            st = _build(tmp, chunks)
            p = _params(score_floor=-1.0, lexical_corroboration_floor=-1.0, unseen_gate_cosine=1.1,
                        unseen_gate_min_terms=2, unseen_gate_min_query_terms=4,
                        unseen_gate_rare_max_pages=1)
            off_domain = "subaru outback timing belt"     # subaru: never seen; outback: one page
            self.assertEqual(search(off_domain, root=Path(tmp), store=st, embed_fn=FAKE, params=p), [])
            # the old rule (never-seen words only) lets it through: this is the leak being closed
            p_old = {**p, "unseen_gate_rare_max_pages": 0}
            self.assertTrue(search(off_domain, root=Path(tmp), store=st, embed_fn=FAKE, params=p_old))
            # single-page words with NO never-seen word: an identifier question, never rejected
            self.assertTrue(search("outback easing curve scale", root=Path(tmp), store=st,
                                   embed_fn=FAKE, params=p))

    def test_rare_terms_counts_distinct_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunks = [_mk("a1", "## A\nalpha shared", source="wiki/test/a.md", doc="wiki/test/a"),
                      _mk("a2", "## B\nalpha shared", source="wiki/test/a.md", doc="wiki/test/a"),
                      _mk("b1", "## C\nshared only", source="wiki/test/b.md", doc="wiki/test/b")]
            st = _build(tmp, chunks)
            conn = st.connect_ro()
            try:
                # alpha: two chunks of ONE page -> rare; shared: two pages -> not rare; zeta: unseen
                self.assertEqual(Store.rare_terms(conn, ["alpha", "shared", "zeta"], 1),
                                 ["alpha", "zeta"])
                self.assertEqual(Store.rare_terms(conn, ["alpha", "shared"], 2), ["alpha", "shared"])
            finally:
                conn.close()

    def test_model_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            st = _build(tmp, [_mk("c0", "## s\nsome text")])
            with self.assertRaises(RuntimeError):
                search("x", root=Path(tmp), store=st, embed_fn=FakeEmbedder(dim=32),
                       params=_params(score_floor=-1.0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
