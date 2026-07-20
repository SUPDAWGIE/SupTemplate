#!/usr/bin/env python3
"""
Ask-Your-Vault index builder CLI.

Subcommands: build | update | stats | check. Both write paths go through a temp store + atomic swap
and report an added/changed/removed delta. `build` re-embeds everything; `update` re-embeds only the
chunks whose content_hash moved. stdout = JSON, stderr = human.

    python <tool-dir>/ask_vault/index.py build
    python <tool-dir>/ask_vault/index.py update     # incremental; exit 2 -> fall back to build
    python <tool-dir>/ask_vault/index.py stats
    python <tool-dir>/ask_vault/index.py check      # exit 2 on problems

`--root` is a MAIN-parser argument and must come BEFORE the subcommand (`index.py --root <p> build`);
a subparser does not know about it.
"""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from params import (DEFAULT_ROOT, SCHEMA_VERSION, cli_hint, die, emit, load_params, note,
                    reconfigure_stdio, store_path)
from corpus import chunk_corpus, iter_source_files
from embed import get_embedder
from store import Store


def _meta(params, embedder, capped):
    return {
        "schema_version": SCHEMA_VERSION,
        "embedding_model": embedder.name, "embedding_dim": embedder.dim,
        "normalize": params["normalize"], "distance_metric": params["distance_metric"],
        "query_prefix": params["query_prefix"], "passage_prefix": params["passage_prefix"],
        "fts_tokenizer": params["fts_tokenizer"],
        "score_floor": params["score_floor"],
        "lexical_corroboration_floor": params["lexical_corroboration_floor"],
        "max_chunk_tokens": params["max_chunk_tokens"],
        "built_at": datetime.now(timezone.utc).isoformat(), "capped_chunks": capped,
    }


def _delta_ids(st: Store, chunks) -> tuple:
    """The content-hash delta as chunk-id LISTS (added, changed, removed) vs the stored index.

    chunk_id is derived from source_path + heading_path + ordinal, content_hash from the text. So an
    edit inside a section keeps its id and moves its hash (`changed`), while inserting a heading
    shifts the ordinals below it and shows up as added+removed. Both are handled the same way.
    """
    new = {c["chunk_id"]: c["content_hash"] for c in chunks}
    old = {}
    if st.path.exists():
        conn = st.connect_ro()
        try:
            old = Store.all_hashes(conn)
        finally:
            conn.close()
    added = [c for c in new if c not in old]
    changed = [c for c in new if c in old and old[c] != new[c]]
    removed = [c for c in old if c not in new]
    return added, changed, removed


def _delta(st: Store, chunks) -> dict:
    added, changed, removed = _delta_ids(st, chunks)
    return {"added": len(added), "changed": len(changed), "removed": len(removed)}


def _capped(chunks, embedder, params) -> int:
    """Chunks whose prefixed, special-tokened sequence would exceed the model max (tail truncation).
    The chunker budgets well under this, so a nonzero count means the cap needs attention."""
    prefix_overhead = max(0, embedder.count_tokens(params["passage_prefix"])
                          - embedder.count_tokens(""))
    trunc_cap = params["model_max_tokens"] - prefix_overhead
    return sum(1 for c in chunks if c["token_count"] > trunc_cap)


# fields baked into the stored rows: if any of these moved, the existing vectors / lexical rows are
# not comparable to freshly-built ones and an incremental update would produce a silently mixed
# index. A full rebuild is the only correct answer.
_INCOMPATIBLE_IF_CHANGED = ("schema_version", "embedding_model", "embedding_dim",
                            "passage_prefix", "fts_tokenizer", "max_chunk_tokens")


def _compat_problems(meta: dict, params: dict) -> list:
    want = {**params, "schema_version": SCHEMA_VERSION}
    return [f"{k}: store {meta.get(k)!r} != params {want.get(k)!r}"
            for k in _INCOMPATIBLE_IF_CHANGED if meta.get(k) != want.get(k)]


def apply_build(root, st: Store, embedder, params) -> dict:
    """The full-rebuild core, embedder injected (see apply_update for why the seam exists)."""
    chunks = chunk_corpus(root, embedder.count_tokens, params)
    if not chunks:
        raise RuntimeError("no chunks produced (check include_globs / the corpus)")
    capped = _capped(chunks, embedder, params)
    note(f"embedding {len(chunks)} chunks with {embedder.name} ...")
    vecs = embedder.encode_passages([c["text"] for c in chunks])
    delta = _delta(st, chunks)      # computed against the OLD store, before the swap
    st.build(chunks, vecs, _meta(params, embedder, capped), dim=embedder.dim)
    return {"pages": len({c["source_path"] for c in chunks}), "chunks": len(chunks),
            "model": embedder.name, "dim": embedder.dim, "capped_chunks": capped, "delta": delta}


def cmd_build(args, params):
    st = Store(store_path(args.root))
    try:
        embedder = get_embedder(params)
        t0 = time.time()
        note(f"chunking corpus under {args.root} ...")
        out = apply_build(args.root, st, embedder, params)
    except RuntimeError as e:
        die(str(e))
    if out["capped_chunks"]:
        note(f"WARNING: {out['capped_chunks']} chunk(s) reached the token cap; "
             f"recall on their tails may suffer")
    emit({"built": True, **out, "elapsed_s": round(time.time() - t0, 2),
          "store": store_path(args.root).relative_to(args.root).as_posix()})


def apply_update(root, st: Store, embedder, params) -> dict:
    """The incremental-reindex core, with the embedder injected (the CLI passes the real e5; the
    tests pass FakeEmbedder). Import-safe and side-effect-free apart from the store swap, mirroring
    search()'s injectable seam — so the delta logic is exercised by tests, not merely re-implemented
    by them.

    Assumes the caller has already checked store/params compatibility (_compat_problems).
    """
    chunks = chunk_corpus(root, embedder.count_tokens, params)
    if not chunks:
        raise RuntimeError("no chunks produced (check include_globs / the corpus)")
    added, changed, removed = _delta_ids(st, chunks)
    by_id = {c["chunk_id"]: c for c in chunks}
    to_insert = [by_id[cid] for cid in added + changed]
    # a changed chunk is deleted and re-inserted, so its row is replaced wholesale in all four
    # tables — which is also what keeps the FTS vocabulary (the honesty gate's corpus) exact
    to_delete = list(removed) + list(changed)
    capped = _capped(chunks, embedder, params)
    vecs = None
    if to_insert:
        note(f"embedding {len(to_insert)} new/changed chunk(s) of {len(chunks)} "
             f"({len(chunks) - len(to_insert)} unchanged, skipped) ...")
        vecs = embedder.encode_passages([c["text"] for c in to_insert])
    # meta is rewritten wholesale (built_at, capped_chunks, floors); the compatibility guard already
    # established that the embedding-affecting fields are unchanged. Written even for a no-op delta,
    # so a touched-but-unedited file clears stats.stale instead of re-triggering every session.
    st.update(to_insert, vecs, to_delete, _meta(params, embedder, capped))
    return {"pages": len({c["source_path"] for c in chunks}), "chunks": len(chunks),
            "embedded": len(to_insert), "skipped_unchanged": len(chunks) - len(to_insert),
            "model": embedder.name, "dim": embedder.dim, "capped_chunks": capped,
            "delta": {"added": len(added), "changed": len(changed), "removed": len(removed)}}


def cmd_update(args, params):
    """Incremental reindex. The corpus still has to be chunked — token counting needs the model's own
    tokenizer, so the model loads either way — but every unchanged chunk skips the embed, which is
    the expensive step by an order of magnitude. Refuses rather than guesses when the store was built
    with different embedding/chunking settings: exit 2 tells the caller to run `build`."""
    st = Store(store_path(args.root))
    if not st.path.exists():
        emit({"updated": False, "reason": "no_index",
              "action": f"{cli_hint('index.py')} build"})
        sys.exit(2)
    conn = st.connect_ro()
    try:
        meta = Store.read_meta(conn)
    finally:
        conn.close()
    problems = _compat_problems(meta, params)
    if problems:
        note("store is incompatible with current params; a full rebuild is required")
        emit({"updated": False, "reason": "mismatch", "problems": problems,
              "action": f"{cli_hint('index.py')} build"})
        sys.exit(2)

    try:
        embedder = get_embedder(params)
        t0 = time.time()
        note(f"chunking corpus under {args.root} ...")
        out = apply_update(args.root, st, embedder, params)
    except RuntimeError as e:
        die(str(e))
    if out["capped_chunks"]:
        note(f"WARNING: {out['capped_chunks']} chunk(s) reached the token cap; "
             f"recall on their tails may suffer")
    emit({"updated": True, **out, "elapsed_s": round(time.time() - t0, 2),
          "store": store_path(args.root).relative_to(args.root).as_posix()})


def _newest_source_mtime(root, params):
    return max((f.stat().st_mtime for f in iter_source_files(root, params)), default=0.0)


def cmd_stats(args, params):
    st = Store(store_path(args.root))
    try:
        conn = st.connect_ro()
    except RuntimeError as e:
        die(str(e))
    try:
        summ, meta = Store.summary(conn), Store.read_meta(conn)
    finally:
        conn.close()
    built = meta.get("built_at")
    built_ts = datetime.fromisoformat(built).timestamp() if built else None
    stale = built_ts is not None and _newest_source_mtime(args.root, params) > built_ts
    emit({**summ, "model": meta.get("embedding_model"), "dim": meta.get("embedding_dim"),
          "built_at": built, "capped_chunks": meta.get("capped_chunks", 0), "stale": stale})


def cmd_check(args, params):
    st = Store(store_path(args.root))
    try:
        conn = st.connect_ro()
    except RuntimeError as e:
        emit({"ok": False, "problems": [str(e)]})
        sys.exit(2)
    try:
        meta, summ = Store.read_meta(conn), Store.summary(conn)
    finally:
        conn.close()
    problems = []
    if meta.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version {meta.get('schema_version')} != {SCHEMA_VERSION}")
    if summ["chunks"] == 0:
        problems.append("index is empty")
    if meta.get("capped_chunks", 0) > 0:
        problems.append(f"{meta['capped_chunks']} chunk(s) hit the token cap (tail truncation)")
    if meta.get("embedding_model") != params["embedding_model"]:
        problems.append(f"store model {meta.get('embedding_model')} != params {params['embedding_model']}")
    emit({"ok": not problems, "problems": problems, **summ})
    sys.exit(0 if not problems else 2)


def main():
    ap = argparse.ArgumentParser(description="Ask-Your-Vault index builder")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="vault root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="full rebuild + atomic swap")
    sub.add_parser("update", help="incremental reindex of changed chunks (exit 2 -> run build)")
    sub.add_parser("stats", help="store summary + staleness")
    sub.add_parser("check", help="integrity report (exit 2 on problems)")
    args = ap.parse_args()
    reconfigure_stdio()
    args.root = args.root.resolve()
    params = load_params(args.root)
    {"build": cmd_build, "update": cmd_update,
     "stats": cmd_stats, "check": cmd_check}[args.cmd](args, params)


if __name__ == "__main__":
    main()
