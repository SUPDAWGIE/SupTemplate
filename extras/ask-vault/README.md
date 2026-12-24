# Ask-Your-Vault — local semantic RAG over the project vault

Plain-language, **cited** search over the project's markdown vault. Local embeddings (no cloud call
in the retrieval path), one gitignored sqlite file, hybrid dense + lexical retrieval. Ask *"how does
the retry backoff work?"* and get page-anchored chunks instead of grepping blindly.

> Installing this for the first time? Read the enable guide — **`extras/ask-vault.md`** in the
> template — not this file. This is the operator doc that lives beside the code once it is in place.

## Setup

```
python -m pip install -r <tool-dir>/ask_vault/requirements.txt
```

- Pulls `sentence-transformers` (+ torch) and `sqlite-vec`. **The first `build` downloads ~2 GB** of
  `intfloat/multilingual-e5-large` weights.
- **Install torch from the CUDA index matching your GPU first** — a plain `pip install torch` yields
  a CPU wheel on many setups and the first embed silently falls back to CPU. See `requirements.txt`.
- Needs a Python whose `sqlite3` allows `enable_load_extension` (for `sqlite-vec`). `store.py` fails
  with a clear message if not.
- `ask.py --answer` additionally needs `pip install anthropic` + `ANTHROPIC_API_KEY`.

## Use

```
python <tool-dir>/ask_vault/index.py build     # full rebuild: chunk -> embed all -> atomic swap
python <tool-dir>/ask_vault/index.py update    # incremental: embed only what changed (exit 2 -> build)
python <tool-dir>/ask_vault/index.py stats     # summary + staleness
python <tool-dir>/ask_vault/index.py check     # integrity (exit 2 on problems)

python <tool-dir>/ask_vault/ask.py "how does the retry backoff work" 2>/dev/null
python <tool-dir>/ask_vault/ask.py "who owns sessions" --k 5 --area wiki/auth 2>/dev/null
python <tool-dir>/ask_vault/ask.py "..." --answer     # grounded answer via the Claude API (optional)
```

stdout is JSON (for the `/sup-ask` skill and any in-repo agent); human notes go to stderr.
**Consumers pipe with `2>/dev/null`** — never `2>&1`, which pollutes the JSON. `--root` is a
main-parser argument on `index.py` and must precede the subcommand.

The human entry point is **`/sup-ask`**, which auto-refreshes a stale index, retrieves, and composes
the cited answer.

## What it does

- **Corpus:** the trees in `include_globs` (default: durable knowledge + working docs), excluding nav
  scaffolding and archives. Each chunk carries a `source_kind` — `durable` or `wip` — so the answer
  layer can prefer durable knowledge and flag a claim sourced from an in-flight working doc. Source
  code is deliberately not indexed; markdown only.
- **Chunks:** heading sections; oversized sections are split (counted with the model's real
  tokenizer) with the heading prepended for context. Plus one **page card** per page — a synthetic
  title + tags + outline + lead chunk that acts as a *router*: it lets a plain-language question find
  a jargon-titled page, and when a card wins, `search()` swaps in that page's best real section so
  the caller gets substance rather than a table of contents.
- **Retrieval:** dense cosine (`sqlite-vec`) + FTS5 BM25 + a trigram arm, fused with **weighted** RRF
  (dense leads; the lexical arms rescue exact identifiers without outvoting semantics on prose), then
  scaled by **page authority** (a durable system page outranks a dated handoff on "how does X work"),
  then collapsed to one result per page for diversity.
- **Honesty:** two independent gates. (1) a semantic floor with a lexical-corroboration rescue;
  (2) an orthogonal **unseen-terms** gate — an off-domain question is built from words the corpus has
  never used (a word found on only one page also counts, but only beside a never-used one:
  `unseen_gate_rare_max_pages`). Both must agree before a query is rejected as off-domain. Neither gate can catch a
  *plausible-but-absent* project topic; the `/sup-ask` grounding discipline owns that case, on
  purpose and by measurement.
- **Reuse:** `search.py`'s `search()` is a pure, import-safe library — any in-repo tool can call it
  (no CLI, no side effects). `index.py`'s `apply_build` / `apply_update` take the embedder as an
  argument for the same reason, so the tests exercise the real code path with `FakeEmbedder`.
- **Incremental refresh:** `update` diffs each chunk's `content_hash` against the store and re-embeds
  only added/changed chunks, applying deletes+inserts across all four tables in one transaction on a
  temp copy, then `os.replace`-swapping it in. A page that is not UTF-8 is skipped with a warning
  that names it, so one bad file cannot stop the whole update. It refuses (exit 2, with a reason) when the store was
  built with different embedding/chunking params — mixed vectors would be a silent corruption, so
  `build` stays the answer there. Note the FTS index *is* the corpus vocabulary the honesty gate
  reads, so keeping FTS rows in step with the delta is what keeps the gate honest.

## Config + calibration

All tunables live in [`params.py`](params.py) (`DEFAULT_PARAMS`, committed — the single source of
truth). The store records the subset it was built with and `search()` refuses a mismatch.

```
python <tool-dir>/ask_vault/eval.py run             # gated: honesty (off-domain) + retrieval regression
python <tool-dir>/ask_vault/eval.py --calibrate     # dump positive/negative cosine bands
python <tool-dir>/ask_vault/eval.py run --no-floors # PURE ranking, honesty gates off (diagnostic only)
```

**`gold.jsonl` is the regression suite** — start from `gold.jsonl.example`, which explains the strata
and the authoring recipe. Re-run `eval.py run` (exit 0) before committing any retrieval change, and
add an item whenever real usage surfaces a miss. Floors can be overridden without editing `params.py`
via a committed `params.local.json` beside it.

**The shipped floors are conservative starting values from a different corpus.** Recalibrate them —
`params.py` carries the measured trade-off table and the reason the bands overlap.

## Tests

```
python -m unittest discover -s <tool-dir>/ask_vault/tests   # fast, no GPU (FakeEmbedder)
```

Output (gitignored): `production/ask_vault/index.sqlite`.

## A note on path-scoped Python rules

If your project has a `.claude/rules/*.md` scoped by a glob like `Tools/**/*.py`, it will nominally
match this tree. Check whether it actually applies: this is **standalone** Python (embeddings +
sqlite) — it imports no host application, drives no editor, and mutates nothing outside its own
gitignored index. Rules written for in-application or automation Python generally do not apply; only
the general hygiene does. Worth stating explicitly in that rule so a future reader is not confused.
