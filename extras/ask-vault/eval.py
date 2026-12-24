#!/usr/bin/env python3
"""
Ask-Your-Vault retrieval eval + floor calibration.

`run` scores the stratified gold set (hit-rate@k + hit@3 + MRR per stratum) and gates the build.
`negative*` strata are scored inversely — a known-absent query SHOULD return empty. `--calibrate`
dumps the top-dense-cosine distributions for positives vs negatives so score_floor and
lexical_corroboration_floor can be set at a separating point on YOUR corpus (e5's cosine band is
corpus-dependent and compressed; inherited floors are a starting guess, not an answer).

    python <tool-dir>/ask_vault/eval.py run
    python <tool-dir>/ask_vault/eval.py --calibrate
    python <tool-dir>/ask_vault/eval.py run --no-floors    # pure ranking, gates disabled (diagnostic)

`gold.jsonl` beside this module is the regression suite. Start from gold.jsonl.example.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from params import DEFAULT_ROOT, die, emit, load_params, reconfigure_stdio
from search import search

DEFAULT_GOLD = Path(__file__).with_name("gold.jsonl")


def load_gold(path: Path):
    if not path.exists():
        die(f"no gold set at {path}. Copy gold.jsonl.example -> gold.jsonl and author items for "
            f"your corpus (the example file explains the strata and the recipe).")
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            items.append(json.loads(line))
    return items


def _hit_rank(results, expected) -> int:
    for i, c in enumerate(results, start=1):
        for field in (c.get("source_path", ""), c.get("doc_id", "")):
            if expected and (field.endswith(expected) or expected in field):
                return i
    return 0


def _metrics(ranks, k):
    n = len(ranks) or 1
    return {"n": len(ranks),
            f"hit@{k}": round(sum(1 for r in ranks if 0 < r <= k) / n, 3),
            "hit@3": round(sum(1 for r in ranks if 0 < r <= 3) / n, 3),
            "mrr": round(sum(1.0 / r for r in ranks if r > 0) / n, 3)}


def cmd_run(args, params):
    gold = load_gold(args.gold)
    if not gold:
        die(f"no gold items in {args.gold}")
    if args.no_floors:      # measure PURE retrieval ranking, honesty gate disabled (diagnostic only)
        params = {**params, "score_floor": -1.0, "lexical_corroboration_floor": -1.0}
    k = params["eval_k"]
    by_stratum = defaultdict(list)
    neg = defaultdict(lambda: [0, 0])       # stratum -> [rejected, total]
    misses = []
    stonewalled = []        # on-corpus queries the honesty gate answered with [] (the recall tax)
    for it in gold:
        res = search(it["query"], k=max(k, 8), root=args.root, params=params)
        stratum = it.get("stratum", "all")
        if stratum.startswith("negative"):
            neg[stratum][1] += 1
            neg[stratum][0] += 0 if res else 1
            if res:
                misses.append({"id": it["id"], "kind": f"{stratum}-should-be-empty",
                               "top": [r["source_path"] for r in res[:2]]})
            continue
        if not res:
            stonewalled.append(it["id"])
        rank = _hit_rank(res, it["expected"])
        by_stratum[stratum].append(rank)
        if rank == 0 or rank > 3:
            misses.append({"id": it["id"], "query": it["query"], "expected": it["expected"],
                           "rank": rank, "empty": not res, "top": [r["source_path"] for r in res[:3]]})
    strata = {s: _metrics(rs, k) for s, rs in by_stratum.items()}
    overall = _metrics([r for rs in by_stratum.values() for r in rs], k)

    # --- INDEPENDENT gates, one per thing that can actually break -------------------------------
    # honesty / off-domain (HARD): a question from outside the project's world must return [].
    # Retrieval owns this and can enforce it — a foreign question brings foreign vocabulary. A leak
    # is a correctness bug: the tool would be claiming coverage it does not have. Never relaxed.
    #
    # honesty / in-domain-absent (TRACKED, NOT gated): a plausible-but-absent project topic is
    # phrased in the vault's own vocabulary, so no retrieval-layer signal separates it from a hard
    # on-corpus paraphrase — measured, their top cosines sit INSIDE the positive range. Gating
    # retrieval on it only buys honesty by stonewalling real questions. The ANSWER LAYER owns it
    # (compose from returned chunks only; decline when they do not answer the question). Tracked so
    # the number is visible rather than quietly assumed.
    #
    # retrieval quality (HARD, realistic): hit@k against a threshold set from what YOUR corpus
    # measurably does, as a REGRESSION guard. Deliberately not an aspiration — a gate pinned above
    # what the system can reach is permanently red, and a permanently red gate is ignored.
    neg_rates = {s: round(ok / n, 3) for s, (ok, n) in neg.items() if n}
    off_rate = neg_rates.get("negative")
    honesty_ok = off_rate is None or off_rate >= params["eval_min_negative_rate"]
    r_thresh = params["eval_min_hit_rate"]
    strat_thresh = params.get("eval_min_hit_rate_by_stratum", {})
    failed = [s for s, m in strata.items()
              if m[f"hit@{k}"] < strat_thresh.get(s, r_thresh)]
    retrieval_ok = not failed

    out = {
        "overall": overall, "by_stratum": strata,
        "gates": {
            "honesty_off_domain": {"hard": True, "ok": honesty_ok, "rate": off_rate,
                                   "min": params["eval_min_negative_rate"],
                                   "n": neg.get("negative", [0, 0])[1]},
            "honesty_in_domain_absent": {"hard": False, "tracked": True,
                                         "owner": "answer layer (compose-from-chunks grounding)",
                                         "rate": neg_rates.get("negative_indomain"),
                                         "n": neg.get("negative_indomain", [0, 0])[1]},
            "retrieval": {"hard": True, "ok": retrieval_ok, "threshold": r_thresh,
                          "per_stratum_threshold": strat_thresh, "failed_strata": failed},
        },
        "stonewalled_on_corpus": {"n": len(stonewalled), "ids": stonewalled},
        "floors": {"score_floor": params["score_floor"],
                   "lexical_corroboration_floor": params["lexical_corroboration_floor"],
                   "unseen_gate_cosine": params["unseen_gate_cosine"],
                   "unseen_gate_min_terms": params["unseen_gate_min_terms"],
                   "unseen_gate_rare_max_pages": params.get("unseen_gate_rare_max_pages", 0)},
        "misses": misses,
    }
    if off_rate is not None:
        out["negative_correct_rate"] = off_rate      # kept top-level for existing consumers
    emit(out)
    if args.no_floors:      # diagnostic mode measures ranking only; it never gates
        sys.exit(0)
    sys.exit(0 if (honesty_ok and retrieval_ok) else 1)


def cmd_calibrate(args, params):
    # Report the exact value the honesty gate uses: the MAX dense cosine over the dense arm (not the
    # rank-1 fused chunk's cosine, which can be a lexically-boosted lower-dense chunk).
    from store import Store
    from embed import get_embedder
    from params import store_path
    gold = load_gold(args.gold)
    embedder = get_embedder(params)
    conn = Store(store_path(args.root)).connect_ro()
    pos, neg = [], []
    try:
        for it in gold:
            qv = embedder.encode_queries([it["query"]])[0]
            dense = Store.dense_query(conn, qv, params["dense_top_n"])
            top = max((s for _, s in dense), default=None)
            if top is None:
                continue
            top = round(top, 4)
            (neg if it.get("stratum", "").startswith("negative") else pos).append(top)
    finally:
        conn.close()

    def band(xs):
        return {"n": len(xs), "min": min(xs, default=None), "max": max(xs, default=None),
                "mean": round(sum(xs) / len(xs), 4) if xs else None}
    emit({"note": "If the bands SEPARATE, set score_floor between the negatives' max and the "
                  "positives' min, and lexical_corroboration_floor just below the positives' min. "
                  "If they OVERLAP (expected on English technical prose), there is no clean floor: "
                  "pick your point on the recall-vs-honesty trade-off, lean on the unseen-terms "
                  "gate for off-domain rejection, and let the answer layer own the rest. Do not "
                  "chase a separating value that is not there.",
          "positive_top_cosine": band(pos), "negative_top_cosine": band(neg),
          "bands_separate": bool(pos and neg and min(pos) > max(neg))})


def main():
    ap = argparse.ArgumentParser(description="Ask-Your-Vault retrieval eval")
    ap.add_argument("cmd", nargs="?", default="run", choices=["run"])
    ap.add_argument("--calibrate", action="store_true", help="dump score distributions instead of gating")
    ap.add_argument("--no-floors", action="store_true",
                    help="disable the honesty floors to measure PURE retrieval ranking (never gates)")
    ap.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args()
    reconfigure_stdio()
    args.root = args.root.resolve()
    params = load_params(args.root)
    (cmd_calibrate if args.calibrate else cmd_run)(args, params)


if __name__ == "__main__":
    main()
