# CLAUDE.md — [PROJECT_NAME]

> [PROJECT_DESCRIPTION]

Loaded on every Claude Code session. Keep it short. Scoped rules auto-load by path; deep references
live in `.claude/docs/`. Read the indices, never snapshot rosters here (they drift).

---

## Reading order (always)

1. **`.claude/critical-rules.txt`** — the always-on invariants (also printed by the session-start hook).
2. **`.claude/docs/context-management.md`** — the "file is the memory" discipline: session-state, context budgets, incremental writing.
3. **`production/session-state/active.md`** — the live session anchor. Check it for work in progress.
4. **`wiki/index.md`** — master catalog for the durable knowledge base (if the wiki workflow is enabled).
5. **The task doc you're about to touch** — `docs/tasks/<name>/` for working docs, or the relevant `wiki/` domain page.

---

## The development flow

`/sup-spec <idea>` is the front door: it reads context, runs a short interview, and routes to the right
phase skill (`/sup-design-feature`, `/sup-improve`, `/sup-diagnose`, `/sup-design-review`). The full gated pipeline
(read → interview → design → clarify → contract → task-map → implement → review → ship) and its two
knobs (ceremony + interview-depth) are documented in
[`.claude/docs/development-workflow.md`](.claude/docs/development-workflow.md).

---

## Scoped rules (auto-loaded by path)

Coding standards live in `.claude/rules/*.md`. Claude Code auto-discovers them every session and
`paths:`-scopes each, so a rule loads only when you touch a matching file. **No `@`-import needed.**
See the roster and their scopes by listing `.claude/rules/`. The exception is the always-on
invariants in `.claude/critical-rules.txt`, which apply on every change even when no path-scoped rule
matches.

---

## Conventions

- **Language:** [PRIMARY_LANGUAGE]
- **Build:** `[BUILD_COMMAND]` (see `.claude/rules/build.md`)
- **Tests:** `[TEST_COMMAND]` (see `.claude/rules/tests.md`)
- **Log prefix:** `[LOG_CATEGORY_PREFIX]` — namespace all loggers with it.
- **Commits:** conventional-commit style (see `.claude/rules/commits.md`).
- **Repo layout:** working docs in `docs/` (task-first), durable knowledge in `wiki/`, gitignored scratch in `production/` (see `.claude/rules/repo-layout.md` and `docs/README.md`).
- **No em dashes** in wiki content: use periods, commas, colons, parentheses.

---

## Agents & skills

- **Agents** — `.claude/agents/` ([`_index.md`](.claude/agents/_index.md) is canonical). Dispatch via the `Agent` tool with `subagent_type: <name>`. Add domain specialists by copying `_template.md`.
- **Skills** — `.claude/skills/` ([`README.md`](.claude/skills/README.md) is canonical). Invoke as slash commands (`/sup-spec`, `/sup-design-feature`, `/sup-build`, `/sup-commit`, …). Skills carry the `sup-` prefix by default (`[SKILL_PREFIX]`, set at init).
- **Hooks** — `.claude/hooks/`, wired in `.claude/settings.json` ([`.claude/docs/hooks-reference.md`](.claude/docs/hooks-reference.md)).
- **Reference docs** — `.claude/docs/` ([`README.md`](.claude/docs/README.md) indexes them): the question-engine spine, the dev-flow doctrine, and infra references.

---

## Session workflow

1. The SessionStart hook prints a briefing (branch, recent commits, WIP tasks, critical rules, session state).
2. Read `production/session-state/active.md` if work is in progress.
3. Work the task; update `active.md` at each milestone (a decision made, a file created, tests run). It is capped at 24 KB and auto-trimmed on start / per turn (`trim-active-state.sh`), archiving any overflow to `production/session-logs/` — append freely, never hand-prune it.
4. The Stop hook (`session-stop.sh`) archives state to `production/session-logs/` each turn — there is deliberately no SessionEnd hook (it silently fails on hard-kill / window-close).
5. Near the context limit, the PreCompact hook dumps critical state so compaction preserves it.

Persistent per-project memory lives in the user-scoped Claude directory (see `memory/README.md`).

---

## Opt-in extras

See [`extras/README.md`](extras/README.md): the Obsidian wiki plugin, the shadow-branch commit
workflow, MCP server wiring. Enable with `./scripts/enable-extra.sh <name>`.

---

## When in doubt

- Prefer reading current files over assuming from memory.
- Update `production/session-state/active.md` at each milestone.
- Don't add features, refactors, or abstractions beyond what the task requires.
- Ask one focused question when ambiguous; don't enumerate options unless asked.
