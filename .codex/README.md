# Codex integration

What Codex reads in this repo, and what it deliberately does not get.

| Path | Role | Source of truth |
|---|---|---|
| `AGENTS.md` | Codex entry point; points at `CLAUDE.md` and the rules | hand-written |
| `.agents/skills/` | Skills, byte-for-byte mirror | `.claude/skills/` via `scripts/sync-agent-skills.sh` |
| `.codex/agents/*.toml` | Custom agents (name, description, instructions) | `.claude/agents/*.md` via the same script |
| `.codex/config.toml` | Project-scoped Codex settings (agent thread limits) | hand-written |

Edit the canonical `.claude/` files only, then run `scripts/sync-agent-skills.sh` (or `.ps1`) and
`--check`. The session-start hook reports skill-mirror drift. Resolve a merge conflict in a mirror by
resolving it in `.claude/` and re-running the script.

## Not shipped: Codex hooks

The template ships no `.codex/hooks.json`. Claude Code hooks are Bash scripts, and a Codex hook that
runs bare `bash` on Windows resolves to the WSL launcher, which fails when no distribution is
installed. Hook execution on Codex Desktop was also not verified in the source project. The safety
the hooks add is carried by rules (`.claude/critical-rules.txt`, `CLAUDE.md`), which Codex reads
through `AGENTS.md`. If you add Codex hooks, use repo-relative commands through a launcher that finds
Git Bash explicitly, and verify them with a real write in a Codex session before relying on them;
discovery or trust alone is not proof that a hook runs.

## Delegation

`max_threads = 5`, `max_depth = 1`: count open agents before planning a handoff. To give new work to
an agent that has finished, use its follow-up task mechanism rather than a plain message.
