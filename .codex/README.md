# Codex integration

What Codex reads in this repo, and what it deliberately does not get.

| Path | Role | Source of truth |
|---|---|---|
| `AGENTS.md` | Codex entry point; points at `CLAUDE.md` and the rules | hand-written |
| `.agents/skills/` | Skills, byte-for-byte mirror | `.claude/skills/` via `scripts/sync-agent-skills.sh` |
| `.codex/agents/*.toml` | Thin adapters: name, description and a pointer to the shared role file | `.claude/agents/*.md` via the same script |
| `.codex/config.toml` | Project-scoped Codex settings (agent thread limits) | hand-written |

An adapter tells the specialist to read its role in `.claude/agents/<name>.md` first, so editing a role's
body needs no regeneration; editing its name or description does. Rules are not loaded automatically in
Codex: `python scripts/agent_rules.py <file>...` lists the ones to read before writing.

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

## Working in Codex

- For a continuation name the task or its latest handoff, and check what actually landed in Git before
  adopting its state. A Claude transcript, personal memory and installed plugins do not exist here.
- Skills may be listed by name only. If a description is missing, open the relevant `SKILL.md`.
- Treat Claude model aliases, `allowed-tools`, `/clear` and mods as host-specific.
- Give blind readers a fresh context (`fork_turns = "none"` where supported) and only their allowed inputs;
  a copy of the conversation would reveal the expected answer.

## Delegation

`max_threads = 5`, `max_depth = 1`: count open agents before planning a handoff. To give new work to
an agent that has finished, use its follow-up task mechanism rather than a plain message.
