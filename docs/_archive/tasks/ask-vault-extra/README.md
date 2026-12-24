---
type: meta
status: wip
created: 2026-07-20
updated: 2026-07-20
tags: [extras, rag, search, tooling, back-port]
---

# Package Ask-Your-Vault as a template extra

Back-port of the Ask-Your-Vault semantic RAG from the two template-derived repos that shipped it,
into `extras/ask-vault/` + `extras/ask-vault.md`, per the ritual in
[`docs/guide/back-port-from-upstream.md`](../../../guide/back-port-from-upstream.md) ("Back-port
workflow (your generic improvement → the template)").

## Sources

| Repo | Tree | Role here |
|---|---|---|
| **SupProject** | `Tools/ask_vault/`, commit `3e2db77a5d` | **The source of truth.** Newest, most generic: page-card chunks, weighted RRF arms, authority fusion weights, incremental `update`, unseen-terms honesty gate. |
| **SupBrain** | `scripts/ask_vault/` | Older. Used ONLY as evidence of what a project-specific extension looks like (its spaced-review "study guard" coupling). That coupling is **not** ported — it is the example of what stays local. |

Upstream spec: `SupProject/docs/tasks/ask-your-vault/design.md` §14 is the back-port plan;
`port-progress.md` is the phase-by-phase measurement record the genericization decisions lean on.

## Deliverables

- [x] `extras/ask-vault/` — the generic code tree (8 modules + tests + requirements + gold example +
      operator README + the `/sup-ask` skill for copying).
- [x] `extras/ask-vault.md` — the enable guide (this is what makes the extra discoverable:
      `scripts/enable-extra.sh` lists `extras/*.md`).
- [x] `extras/README.md` table row.
- [x] `CHANGELOG.md` entry + `template-version.txt` bump (new capability ⇒ MINOR).
- [x] Unit tests run green against the **packaged** tree (FakeEmbedder, GPU-free).

## Genericization decisions

Each one is a place where a SupProject fact had to become a knob, a documented default, or a note.

| # | SupProject specific | Shipped here |
|---|---|---|
| 1 | `LOG_PREFIX = "SupProjectAsk:"` | `LOG_PREFIX = "VaultAsk:"` with a SET-ME comment pointing at the project's log-category prefix (the one `init.sh` prompts for and `CLAUDE.md` records). **Not** a literal bracketed token — `init.sh` and `find-placeholders.sh` both scan only `.md/.sh/.ps1/.json/.txt/.example`, so a token inside a `.py` would never be substituted and never be caught. See "Deviation" below. |
| 2 | Hardcoded `Tools/ask_vault/...` in error messages | `params.cli_hint()` derives the path from `__file__`, so messages name the real location whether the tree was copied to `Tools/` or `scripts/`. |
| 3 | `_source_kind` hardcoded `wiki/` ⇒ durable | `durable_roots` param (default `["wiki"]`). |
| 4 | `_weight_class` hardcoded `wiki/debug/` ⇒ incident | `incident_path_prefixes` param (default `["wiki/debug/"]`). |
| 5 | Floors `0.80/0.80` (recall-first, chosen **after** measuring that corpus) | `0.84/0.84` — the measured honesty-first point. An **un**calibrated install should err toward "I don't know" over confidently wrong. Both rows of the measured trade-off table are in `params.py`; the flip is one line. |
| 6 | `eval_min_hit_rate 0.85` + per-stratum thresholds pinned to a measured 1.000 | `0.70` and `{}`. A gate pinned above what a fresh corpus reaches is permanently red, and a permanently red gate gets ignored. The guide's calibrate step says to re-pin from **your** measured baseline. |
| 7 | `exclude_path_prefixes: ["docs/tasks/ask-your-vault/"]` | `[]` + the measured self-reference defect written into the comment and the gold example header. A plausible-looking default would read as coverage the install does not have. |
| 8 | `gold.jsonl` (45 items, VR/UE5 topics) | `gold.jsonl.example` — the schema, the strata, the authoring recipe, and neutral illustrative rows. A gold set is corpus-specific by construction. |
| 9 | README §"Note on `.claude/rules/mcp-python.md`" | Dropped (a SupProject rule). The guide notes the general case: a path-scoped Python rule may nominally match this tree. |
| 10 | Example queries (`force-grab mass override`, `flow field`, `USUP_GrabbableComponent`) | Neutral equivalents throughout code, tests, skill, and docs. |
| 11 | SupBrain's `apply_study_guard` / scheduler coupling | Not ported. Named in the guide as the worked example of a project-specific extension layered on the generic core. |
| 12 | Cross-lingual query handling (SupBrain) | `lang="en"` kept as the documented seam; the guide describes SupBrain's **agent-side query-translation** pattern for multilingual vaults (translate the query into the content's language before searching, answer in the user's). |

## Deviation from the brief, and why

The brief asked for `LOG_PREFIX` "via the template's project-prefix placeholder convention". Taken
literally that means the bracketed token in `params.py`. It was **not** done, because:

- `init.sh` substitutes placeholders only in `*.md *.sh *.ps1 *.json *.txt *.example` — a `.py` file
  is never touched, so the token would survive init verbatim and the tool would print
  a bracketed literal as its log prefix forever.
- `scripts/find-placeholders.sh` scans the same extension set, so nothing would catch it.
- Putting the token in the **guide** (`extras/ask-vault.md`, a scanned `.md` under a scanned dir)
  is exactly the bug fixed in template 2.1.1-alpha: a literal token in doc prose trips
  `find-placeholders.sh` permanently and gets mangled by a fresh `init.sh`.

So the prefix ships as a working default plus a SET-ME comment naming the convention, and the enable
guide carries it as an explicit step. Same outcome, no broken token.

## Verification

```bash
python -m unittest discover -s extras/ask-vault/tests
```

**33 tests, OK, 0.53 s** — FakeEmbedder only, no GPU and no model download. 28 ported from the
reference tree, 5 added here for the genericization seams (`durable_roots`, `incident_path_prefixes`,
per-segment ephemeral matching, `cli_hint`, and authority weighting end-to-end through `search()`).

Not verified here (needs a real corpus + GPU, and is the enabling project's job): a real `build`,
`eval.py` numbers, live retrieval quality. The guide's calibrate step is where that happens.
