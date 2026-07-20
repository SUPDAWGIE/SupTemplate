#!/usr/bin/env python3
"""
Ask-Your-Vault query CLI (the driver over the pure search() core).

    python <tool-dir>/ask_vault/ask.py "how does the retry backoff work?" 2>/dev/null
    python <tool-dir>/ask_vault/ask.py "which service owns sessions?" --k 5 --area wiki/auth 2>/dev/null
    python <tool-dir>/ask_vault/ask.py "..." --answer     # compose a grounded answer via the Claude API

stdout = JSON (results [+ answer]); stderr = human progress. Consumers pipe with `2>/dev/null` for
pure-JSON stdout — never `2>&1`, which interleaves the log lines into the JSON and breaks the parser.
The human entry point is `/sup-ask`, which composes the cited answer from `results`.
"""

import argparse
import time
from pathlib import Path

from params import DEFAULT_ROOT, die, emit, load_params, note, reconfigure_stdio
from search import search


def _compose(query, results, params):
    """Optional --answer: a grounded, citation-validated answer. Skipped on a no-hit. Requires the
    `anthropic` extra + ANTHROPIC_API_KEY; degrades to a note if absent (never crashes).

    Note this is the WEAKER grounding path. The /sup-ask skill composing from `results` itself is the
    default and the better one: it can read a cited page for context, weigh durable against wip, and
    decline a plausible-but-absent question. This flag exists for non-agent consumers."""
    if not results:
        return {"answer": None, "citations": []}
    import os
    key = os.environ.get("ANTHROPIC_API_KEY")
    try:
        import anthropic
    except ImportError:
        note("--answer needs the anthropic extra: pip install anthropic (skipping compose)")
        return {"answer": None, "citations": []}
    if not key:
        note("--answer needs ANTHROPIC_API_KEY in the environment (skipping compose)")
        return {"answer": None, "citations": []}
    passages = [f"[{i+1}] ({c['source_path']}) {c['text']}" for i, c in enumerate(results)
                if c.get("text")]
    prompt = ("Answer the question ONLY from the passages below. If they do not contain the answer, "
              "say so. Cite each claim with its [n]. Do not use outside knowledge.\n\n"
              f"QUESTION: {query}\n\nPASSAGES:\n" + "\n\n".join(passages))
    client = anthropic.Anthropic(api_key=key)
    msg = client.messages.create(
        model=params["answer_model"], max_tokens=params["answer_max_tokens"],
        temperature=params["answer_temperature"], messages=[{"role": "user", "content": prompt}])
    answer = "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")
    valid = [c["source_path"] for c in results if c.get("text")]
    cited = [sp for sp in valid if sp in answer or f"({sp})" in answer]
    return {"answer": answer, "citations": cited or valid[:1]}


def main():
    ap = argparse.ArgumentParser(description="Ask-Your-Vault query")
    ap.add_argument("query")
    ap.add_argument("--k", type=int)
    ap.add_argument("--area", help="scope to a domain: 'wiki/<domain>', bare '<domain>', or 'docs/<task>'")
    ap.add_argument("--lang", choices=["en"],
                    help="reserved seam; every chunk is tagged 'en' (see corpus.py header)")
    ap.add_argument("--answer", action="store_true", help="compose a grounded answer via the Claude API")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args()
    reconfigure_stdio()
    root = args.root.resolve()
    params = load_params(root)

    t0 = time.time()
    try:
        results = search(args.query, k=args.k, area=args.area, lang=args.lang, root=root, params=params)
    except RuntimeError as e:
        die(str(e))
    out = {"query": args.query, "k": args.k or params["top_k_default"],
           "elapsed_ms": round((time.time() - t0) * 1000, 1), "warm": False,
           "results": results}
    if args.answer:
        out.update(_compose(args.query, results, params))
    emit(out)


if __name__ == "__main__":
    main()
