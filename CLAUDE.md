# CLAUDE.md — [PROJECT_NAME]

> [PROJECT_DESCRIPTION]

This file is loaded on every Claude Code session. Keep it short and let `@`-imports pull in scoped rules.

---

## Reading order (always)

1. **`.claude/docs/context-management.md`** — the "file is the memory" philosophy, session-state workflow, context budgets. Read this once; it informs how you work.
2. **`production/session-state/active.md`** — the active session anchor. Check for ongoing work.
3. **`wiki/index.md`** (if wiki workflow enabled) — master catalog for the project's knowledge base.
4. **Relevant domain/feature doc** — whatever you're about to touch.

---

## Scoped rules (auto-loaded via `@`-import)

@.claude/rules/docs.md
@.claude/rules/tests.md
@.claude/rules/commits.md
@.claude/rules/build.md

Add project-specific rule files under `.claude/rules/` and `@`-import them here.

---

## Conventions

- **Language:** [PRIMARY_LANGUAGE]
- **Build:** `[BUILD_COMMAND]` (also documented in `.claude/rules/build.md`)
- **Tests:** `[TEST_COMMAND]`
- **Log prefix:** `[LOG_CATEGORY_PREFIX]` (use this prefix for all loggers to namespace project output)
- **Commit style:** see `.claude/rules/commits.md`
- **No em dashes** in wiki content; use periods, commas, colons, parentheses.

---

## Session workflow

1. SessionStart hook prints context briefing (branch, recent commits, WIP features, session state).
2. Read `production/session-state/active.md` if work is in progress.
3. Work the task, updating `active.md` at milestones.
4. At session end, the SessionEnd hook archives state to `production/session-logs/`.
5. If approaching context limits, the PreCompact hook dumps critical state so compaction preserves it.

Persistent memory lives at `~/.claude/projects/<path-hash>/memory/`. Use it for facts that survive across sessions. See `memory/README.md` for the path resolution story and `docs/memory-patterns.md` for what to save vs. what not to.

---

## Agents & skills

- **Agents** live in `.claude/agents/`. See [`.claude/agents/README.md`](.claude/agents/README.md). Dispatch via the `Agent` tool with `subagent_type: <name>`.
- **Skills** live in `.claude/skills/`. See [`.claude/skills/README.md`](.claude/skills/README.md). Invoke via slash commands: `/session-start`, `/design-feature`, `/code-review`, etc.
- **Hooks** live in `.claude/hooks/`. See [`.claude/docs/hooks-reference.md`](.claude/docs/hooks-reference.md).

Add your own: copy `_template.md` (agents, rules) or `_template/SKILL.md` (skills), fill in, test.

---

## Opt-in extras

See [`extras/README.md`](extras/README.md) for features that require setup: the Obsidian wiki plugin, the shadow-branch commit workflow, MCP server wiring.

---

## When in doubt

- Prefer reading current code/files over assumptions from memory.
- Update `production/session-state/active.md` at each significant milestone.
- Don't add features, refactors, or abstractions beyond what the task requires.
- Ask one focused question when ambiguous; don't enumerate options unless asked.
