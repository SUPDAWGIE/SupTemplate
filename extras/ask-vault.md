# Extra: Ask-Your-Vault (local semantic RAG search)

Plain-language, **cited** search over your project's markdown vault. Ask *"how does the retry backoff
work?"* or *"what did we decide about session invalidation?"* and get page-anchored answers with
citations, instead of grepping for words you hope someone used.

Local embeddings on your GPU, one gitignored sqlite file, hybrid dense + lexical retrieval, and a
`/sup-ask` skill that keeps the index fresh so nobody reindexes by hand. Nothing leaves the machine
in the retrieval path.

---

## What it does

- **Corpus:** your `wiki/**` (durable knowledge) + `docs/**` (working docs), markdown only — no
  source code. Nav scaffolding and `_archive/` are excluded. Every chunk is tagged `durable` or
  `wip`, so an answer can prefer durable knowledge and flag a claim that came from an in-flight doc.
- **Chunks:** one per heading section, plus a synthetic **page card** per page (title + tags +
  outline + lead). The card is a router — it lets a plain-language question find a page whose
  sections are written in jargon, then hands back the page's best real section.
- **Retrieval:** dense cosine + BM25 + trigram, fused with weighted RRF, scaled by page authority
  (a durable system page beats a dated handoff on "how does X work"), one result per page.
- **Honesty:** an off-domain question ("how long should sourdough ferment?") returns `[]` rather than
  a confident wrong answer. Two independent gates enforce it — see "The one thing it cannot do".
- **Refresh:** editing a page marks the index stale; `/sup-ask` runs an incremental update that
  re-embeds only what changed (tens of chunks, not thousands).

Built and measured in two template-derived projects before being packaged here.

---

## Why you might want it

- Your vault has outgrown what you can hold in your head, and Grep only finds words you already know.
- You want an agent to answer from **your** documented decisions, with citations you can check —
  not from its impression of your codebase.
- You want the "where did we write that down?" question to have a real answer.

## Why you might NOT want it

- **Small vault.** Under ~50 pages, Grep plus a good `index.md` genuinely wins. This is machinery.
- **No GPU.** It runs on CPU, but a full build goes from ~2 minutes to a long coffee break, and each
  cold query pays a slow model load.
- **You won't calibrate it.** The honesty floors and the gold set are per-corpus. Skipping the
  calibrate step leaves you with someone else's numbers on your vault.
- **Disk / bandwidth constrained.** ~2 GB of model weights, one-time.

---

## Prerequisites

- **Python 3.9+** whose `sqlite3` allows `enable_load_extension` (needed by `sqlite-vec`). Some stock
  Windows builds disable it; the tool fails with a clear message if so.
- **~2 GB disk** for the embedding model (one-time download), plus a few MB for the index.
- **A CUDA GPU** strongly recommended.
- A vault with **YAML frontmatter** (`title`, `tags`) on its pages — the page cards lean on it. It
  degrades gracefully without, but you lose the biggest single retrieval win.
- `production/` gitignored (this template ships that) — the index lives there.

---

## Enable

### 1. Copy the tree in

Per `.claude/rules/repo-layout.md`, a durable capability owned by a skill goes in `Tools/`. If your
project keeps tooling in `scripts/`, use that instead — the code derives its own paths, so both work
and nothing needs editing.

```bash
mkdir -p Tools
cp -r extras/ask-vault Tools/ask_vault
rm -rf Tools/ask_vault/skills          # the skill goes to .claude/, step 5
mv Tools/ask_vault/gold.jsonl.example Tools/ask_vault/gold.jsonl   # you rewrite this in step 6
```

> **Note the rename:** the extras folder is `ask-vault` (hyphen, so `enable-extra.sh` finds it), the
> installed package is `ask_vault` (underscore, because Python imports it). Keep it two levels below
> the repo root — `params.DEFAULT_ROOT` is `parents[2]`. If you nest it deeper, fix that one line;
> `index.py stats` reporting 0 pages is the symptom.

### 2. Install the dependencies — torch FIRST

The order matters. `sentence-transformers` will pull a **CPU** torch wheel transitively if none is
installed, and the first embed then falls back to CPU silently: correct results, 10-50x slower, easy
to miss.

```bash
# 1. torch, from the index matching your GPU's compute capability.
#    Blackwell (RTX 50-series, sm_120) needs cu128:
pip install torch --index-url https://download.pytorch.org/whl/cu128
#    Older cards: check https://pytorch.org for your CUDA version's index URL.

# 2. verify BEFORE continuing — this is the whole point of doing torch first
python -c "import torch; print(torch.cuda.is_available(), torch.version.cuda)"

# 3. the rest
pip install -r Tools/ask_vault/requirements.txt
```

Also on Blackwell: **`int8` quantization is broken; use `float16`** (already the default in
`params.py`). `embed.py` degrades to CPU with a loud `note()` rather than silently, so a
misconfigured environment is visible — but only if you read stderr.

### 3. Set your project's log prefix

In `Tools/ask_vault/params.py`, near the top:

```python
LOG_PREFIX = "VaultAsk:"        # -> e.g. "AcmeAsk:"
```

Use the log-category prefix `init.sh` prompted you for — the one your `CLAUDE.md` Conventions section
records — with `Ask:` appended, so this tool's stderr namespaces with the rest of your logging.

(It ships as a working string rather than a bracketed placeholder token on purpose: `init.sh`
substitutes placeholders only in `.md/.sh/.ps1/.json/.txt/.example`, never in `.py`, so a token here
would survive init verbatim and print as your log prefix forever.)

### 4. Point it at your corpus

Still in `params.py`, the `include_globs` block. The defaults assume this template's layout:

```python
"include_globs": ["wiki/**/*.md", "docs/**/*.md"],
"exclude_names": [...],           # nav / generated index pages — extend for your project
"exclude_path_parts": ["_archive"],   # empty this list to include history
"exclude_path_prefixes": [],      # <- SET THIS, see the warning below
"durable_roots": ["wiki"],        # which trees are "durable" vs "wip"
"incident_path_prefixes": ["wiki/debug/"],   # postmortems: down-weighted, never buried
```

> **Set `exclude_path_prefixes` to wherever you keep this tool's own eval notes** (e.g.
> `["docs/tasks/ask-vault/"]`). Your gold set's off-domain probes get quoted verbatim in those notes;
> if they are indexed, those words enter the corpus vocabulary and defeat both honesty gates at once.
> This is measured, not theoretical: in the reference project the progress doc became the **top dense
> hit for its own off-domain probe**, and a user asking about sourdough got a confident answer.

If your durable knowledge does not live in `wiki/`, set `durable_roots` and adjust the
`fusion_weights` path classes — they encode *answer authority*, not quality, and are meant to be
tuned to your layout. Setting every weight to `1.0` disables authority weighting entirely, which is a
reasonable choice for a flat vault.

### 5. Wire the `/sup-ask` skill

```bash
mkdir -p .claude/skills/sup-ask
cp extras/ask-vault/skills/sup-ask/SKILL.md .claude/skills/sup-ask/SKILL.md
```

- If you changed the skill prefix at init, rename the folder and the `name:` field to match — the
  `validate-skill-prefix.sh` hook will nudge you otherwise.
- If you put the tool anywhere other than `Tools/ask_vault/`, update the four command paths in the
  skill body (it says so at the top).
- Register it in `.claude/skills/README.md` alongside the other skills.

### 6. First build, then calibrate

```bash
python Tools/ask_vault/index.py build     # first run downloads ~2 GB; then ~1-2 min on a GPU
python Tools/ask_vault/index.py check     # exit 0 = clean
python Tools/ask_vault/ask.py "a question you know the answer to" 2>/dev/null
```

Eyeball those citations before trusting anything. Then author the gold set — **this is the step
people skip and regret**:

```bash
# Tools/ask_vault/gold.jsonl — the file explains the strata and the recipe.
# ~30-45 items: ~65% paraphrases, ~15% exact identifiers, ~15% negatives, rest incident pages.
python Tools/ask_vault/eval.py --calibrate     # cosine bands for positives vs negatives
python Tools/ask_vault/eval.py run             # gates; re-pin eval_min_hit_rate below what you measure
```

**Expect the bands to overlap.** On English technical prose the embedding's cosine is compressed:
in the reference corpus, pure off-topic queries scored up to 0.837 while the hardest *genuine*
paraphrase scored 0.810. There is no floor that admits every real question and rejects every foreign
one. `params.py` carries the measured trade-off table — pick your row deliberately:

| floors | hit@8 | real questions stonewalled | off-domain rejected |
|---|---|---|---|
| **0.84 / 0.84** (shipped) | 0.744 | 10 / 39 | 6/6 |
| 0.82 / 0.82 | 0.949 | 2 / 39 | 5/6 |
| 0.80 / 0.80 | 1.000 | 0 / 39 | 5/6 |

The shipped default is the honesty-first row, because an uncalibrated install should prefer "I don't
know" over confidently wrong. Once you have your own numbers, most vaults will want to move down —
the unseen-terms gate carries most of the off-domain load anyway. One line each in `params.py`.

### 7. Tell `CLAUDE.md` when to reach for it

Paste this into your `CLAUDE.md` (a "Asking the vault" section near the reading-order guidance).
It is written as a **complement** to reading the index pages, not a replacement:

```markdown
## Asking the vault (semantic search)

`/sup-ask <question>` runs cited semantic search over `wiki/` + `docs/` (`Tools/ask_vault/`).
It complements the reading order above — it does not replace it.

- **Reach for it** when the question is a paraphrase: "how does X work", "what did we decide
  about Y", "where is Z documented". You do not need to know the vault's wording.
- **Use Grep/Glob instead** for exact strings, symbols, filenames, or literals — faster, and no
  model load.
- The index **auto-refreshes** when pages change; never reindex by hand. Only the first-ever
  build (a ~2 GB model download) needs a go-ahead.
- Consumers of the raw CLI pipe with `2>/dev/null` (stdout is pure JSON, stderr is progress) —
  never `2>&1`.
- Every claim from the vault is **cited** with its `source_path`. A `durable` (wiki) citation
  outranks a `wip` (docs) one on conflict; a `wip` citation may describe a plan never built.
- If the tool errors, fall back to Grep over `wiki/**` + `docs/**` and say so.
```

---

## Verify it works

```bash
python -m unittest discover -s Tools/ask_vault/tests   # 33 tests, no GPU needed
python Tools/ask_vault/index.py stats                  # pages/chunks/model/stale
python Tools/ask_vault/index.py check                  # exit 0
python Tools/ask_vault/eval.py run                     # exit 0 once your gold set is authored
```

Then the three cases that matter, by hand:

| Ask | Expect |
|---|---|
| A real question you know the vault answers | The canonical page in the top few, cited |
| Something clearly off-domain ("best espresso grind size") | **0 results** |
| A plausible-but-absent *project* topic | Confident, real, **wrong-topic** chunks — and `/sup-ask` must decline |

That third row is not a bug. See below.

---

## The one thing it cannot do

Retrieval can reject a question from **outside** your project's world, because it arrives carrying
vocabulary your vault has never used. It **cannot** reject a plausible-but-absent question from
*inside* it — "how does our multiplayer matchmaking work" is phrased in your vault's own vocabulary,
so its scores sit squarely inside the normal positive range. Every shape-based alternative was tried
and measured worse than plain cosine, which itself overlaps.

So the tool will hand back real, confident chunks about neighbouring systems, and **the `/sup-ask`
skill's Phase 3 grounding discipline is the only thing that catches it.** That is why the skill spells
it out at length instead of leaving it to judgement, why `eval.py` tracks that stratum without gating
on it, and why the recommendation is to keep the skill's Phase 3 intact if you edit anything.

---

## Extending it (and what NOT to bring back)

The retrieval core is deliberately generic. Project-specific behavior belongs in **your** copy, not
upstream. A worked example from the older of the two reference implementations: it is a
spaced-repetition study vault, so it wraps `search()` with a "study guard" that withholds chunks from
pages due for review that day — the whole point being that effortful recall is the goal. That
coupling is genuinely useful *there* and meaningless anywhere else, so it is not in this package. If
your project has a similar hook, layer it on top of `search()` (which is pure and import-safe for
exactly this reason) rather than editing the core.

**Multilingual vaults.** Every chunk is tagged `lang: "en"` and `--lang` filters on it, but nothing
detects language — this is a documented seam, not a finished feature. Before you reach for per-chunk
language tagging, know that the same reference project found the cheaper fix works better:
**agent-side query translation.** The embedding model retrieves cross-lingually poorly, so its skill
translates the question into the language of the content likely to answer it, searches with that
(optionally merging results from both languages), and answers in the user's language. That is a
handful of lines in your `SKILL.md`, and it beats tagging.

---

## Disable / remove

```bash
rm -rf Tools/ask_vault .claude/skills/sup-ask production/ask_vault
```

Then drop the "Asking the vault" section from `CLAUDE.md` and the skill's row from
`.claude/skills/README.md`. Nothing else in the template references it — no hooks, no settings, no
rules. The model weights stay in your HuggingFace cache; clear that separately if you want the
2 GB back.
