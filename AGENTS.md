# AGENTS.md — [PROJECT_NAME]

> [PROJECT_DESCRIPTION]

Portable entry point for AI coding tools that read `AGENTS.md` (Codex, Cursor, Aider, Cline and
others). Claude Code reads `CLAUDE.md`, which is the canonical project policy for completion,
delegation, verification and model selection. Read it; this file only adds what another client needs
to reach the same rules.

## How this repo is wired for other clients

- **Rules:** `.claude/rules/*.md`, each scoped by its `paths:` frontmatter. Claude Code loads them
  automatically; you must read the ones whose `paths:` match your outputs before writing. Reuse rules
  already read in this session.
- **Always-on invariants:** `.claude/critical-rules.txt`. They apply to every change.
- **Skills:** canonical in `.claude/skills/`; `.agents/skills/` is a byte-for-byte mirror generated
  by `scripts/sync-agent-skills.sh` (or `.ps1`). Never edit the mirror; edit the canonical skill and
  re-run the script. Relative links inside a skill resolve from `.claude/skills/<name>/`, so
  `../../docs/x.md` means `.claude/docs/x.md`, not a path under `.agents/`.
- **Agents:** canonical in `.claude/agents/*.md`; `.codex/agents/*.toml` is generated from them by
  the same script. Provider-specific model metadata in an agent file does not configure other
  clients; inherit the session model.
- **Reference docs:** `.claude/docs/` (the lifecycle is `development-workflow.md`).

## Task context

Work in the existing checkout and current branch unless the owner asks otherwise. Search named
symbols and files directly; use `wiki/index.md` for unfamiliar domain ownership; resume long work
from its `docs/tasks/<name>/` record. Complete authorized work through appropriate verification; do
not add agents, full test suites or approval pauses only because a workflow phase ended. Keep the
independent-review and authorization boundaries in `CLAUDE.md`.

## Critical gotchas

1. Commit by exact file pathspec on the commit (`git commit -F - -- <file>...`); never `git add -A`.
2. Never `git stash`, `git checkout -- .`, `git restore .` or `git reset --hard`: parallel sessions
   share the working tree.
3. Publishing (push, release, deploy) needs explicit owner authorization.

## Build and test

```
[BUILD_COMMAND]
[TEST_COMMAND]
```

Language: [PRIMARY_LANGUAGE]. Log prefix: `[LOG_CATEGORY_PREFIX]`.
