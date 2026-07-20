---
name: sup-ask
description: "Use when the user asks a plain-language question about the project's own knowledge — \"how does X work?\", \"what did we decide about Y?\", \"where in the vault is Z?\", \"ask the vault about ...\" — and wants a cited answer instead of a guess. Semantic RAG over the project's markdown vault. For exact strings, symbols, or filenames use Grep/Glob instead (faster, no model load)."
argument-hint: "<question> [--area <domain>] [--k N]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-ask <question> [--area …] [--k N]`:

You are the **answer conductor** over Ask-Your-Vault. The tool returns cited chunks; **you compose
the answer from them**. You do not add knowledge that is not in the chunks — see Phase 3, which is
the honesty backstop this whole surface depends on.

> **Paths.** This skill assumes the tool tree was copied to `Tools/ask_vault/`. If it lives somewhere
> else (e.g. `scripts/ask_vault/`), adjust the four commands below to match — nothing else changes.

## Phase 1: Make sure the index exists and is fresh (the user never reindexes by hand)

1. Run `python Tools/ask_vault/index.py stats`.
2. **Errors with a "no index" message** → the index was never built. Say so and offer to build it:
   `python Tools/ask_vault/index.py build`. The **first-ever** build downloads ~2 GB of embedding
   model weights, so it needs a go-ahead. Later builds do not (the weights are cached).
3. **`stale: true`** (vault pages changed since the last build) → **refresh automatically**, no
   permission needed, and say so in one line. Use the incremental path:
   `python Tools/ask_vault/index.py update` — it re-embeds only the chunks whose content actually
   moved (a normal session's edits are tens of chunks out of thousands: well under a minute).
   **If it exits 2** it refused on purpose — the store was built with different embedding/chunking
   params, or there is no store. Its JSON carries the `reason` and an `action`; follow that (usually
   a full `build`).
4. Otherwise proceed on the current index.

## Phase 2: Retrieve

```bash
python Tools/ask_vault/ask.py "<question>" [--k N] [--area <domain>] 2>/dev/null
```

**stdout is pure JSON; stderr is human progress.** Discard stderr with `2>/dev/null` when you parse —
**never `2>&1`**, which interleaves the log lines into the JSON and breaks the parser.

- `--area` scopes to a domain and accepts `wiki/<domain>`, bare `<domain>`, or `docs/<task>`. Pass it
  only if the user scoped the question; an unnecessary scope hides the right answer when it lives
  elsewhere.
- `--k` defaults to 8. Raise it for a survey question, lower it for a pinpoint one.
- If the tool itself errors (missing deps, no GPU, broken store), **fall back to Grep/Glob over the
  vault** and say you did. Never block on the tool.

Each result carries `source_path`, `heading_path`, `source_kind` (`durable` = the knowledge base,
`wip` = working docs), `dense_cosine`, and sometimes `matched_via: "page_card"` (the page was routed
by its title/tags card, and the text you got is that page's best real section).

## Phase 3: Compose the cited answer — the grounding discipline

**This phase is the honesty backstop, not a formatting step.** Retrieval rejects questions from
*outside* the project's world (they arrive carrying vocabulary the vault has never used). It
deliberately does **not** reject a plausible-but-absent *project* topic — "how does our multiplayer
netcode work", "where's the photo mode spec" — because such a question is phrased in the vault's own
vocabulary and its scores sit inside the normal range. This was measured and confirmed unfixable at
the retrieval layer. Retrieval will hand you real, confident-looking chunks about neighbouring
systems. **You are the only thing standing between that and a fabricated answer.**

- **Compose only from the returned chunks.** No outside knowledge, no inference from the codebase you
  happen to remember, presented as vault content.
- **If the chunks do not actually answer the question, say so plainly** — "the vault doesn't cover
  this" — and name what it *does* have nearby, as a clearly-labelled offer, not as the answer. Read
  the returned text and ask yourself whether it answers *this* question. A near-miss chunk is a miss.
  **Never stretch one into an answer.** This failure is silent and confident; it is the one to guard.
- **If `results` is empty**, say nothing relevant was found (do not fabricate). Suggest rephrasing,
  widening or dropping `--area`, or a rebuild if `stats` looked stale.
- **Cite every claim** with its `source_path`, plus the `heading_path` when it locates the claim
  usefully. No un-attributed sentence — page-anchored answers are the entire point.
- **Prefer `source_kind: durable` on conflict.** When a durable page and a working doc disagree, the
  durable page is the current statement; flag the divergence rather than silently picking.
- **Flag `wip` citations** as coming from an in-flight working doc — it may describe a plan that was
  never built, or was built differently.
- You may `Read` a cited page for fuller context before composing (often worth it — the chunk is an
  excerpt, and retrieval finds the right PAGE more reliably than the right SECTION). Reading a cited
  page is still grounded; reading an *uncited* page to fill a gap is not — if you go there, you are
  answering from the repo, so say that instead of implying vault coverage.

## Rules

- **Cite everything.** No un-attributed sentence.
- **Don't invent.** The chunks are the evidence. If they don't answer it, the answer is "not covered".
- **Don't reindex by hand and don't ask permission for a routine refresh** — only the first-ever
  build (the model download) needs a go-ahead.
- **Semantic search is for meaning; Grep is for strings.** An exact symbol, filename, or literal is a
  Grep/Glob job — don't pay the model load for it.
- **`2>/dev/null`, never `2>&1`.**
- Retrieval quality is regression-gated by `Tools/ask_vault/gold.jsonl` + `eval.py`. If a real
  question retrieves badly, that is a gold-set item worth adding — mention it to the user rather
  than silently tuning params.
