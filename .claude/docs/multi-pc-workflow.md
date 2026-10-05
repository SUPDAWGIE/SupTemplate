# Working from several PCs or with several people

When people work on [PROJECT_NAME] from separate PCs, each with their own clone and their own
Claude Code or Codex agent, **Git is the only thing the PCs share.** Everything below exists because
something that looked shared was actually local to one PC.

## Shared vs per-PC

| Shared through Git | Local to one PC (and one OS user) |
|---|---|
| `CLAUDE.md`, `AGENTS.md`, `.claude/rules`, `.claude/skills` + the `.agents/skills` mirror, `.claude/settings.json`, `.codex/` | Claude auto-memory and the personal `~/.claude/CLAUDE.md` (the other person's agent never sees them) |
| `wiki/`, `docs/`, source, scripts, tooling | `.claude/settings.local.json`, `production/`, virtual environments, environment variables, generated IDE files |

A project rule an agent must follow belongs in a repo file (a rule, `CLAUDE.md`, a skill or a wiki
page), never only in one person's memory.

## Per-PC values

Never commit a per-machine value: install paths, credentials, personal agent settings (output style,
model, permissions), generated IDE/solution files. Read them from environment variables or ignored
files, and document each one here:

| Value | Purpose | How to set it |
|---|---|---|
| `.claude/settings.local.json` | Personal agent permissions and output style | Claude Code writes it; seeded from `.example` by `init` |
| _(add your project's per-PC values)_ | | |

## New PC or new user

1. Clone, then fetch any LFS objects or submodules the project uses.
2. Install the toolchain for `[BUILD_COMMAND]`; set the per-PC values above.
3. Run `[BUILD_COMMAND]`, then `scripts/sync-agent-skills.sh --check`.
4. Open the clone in Claude Code or Codex as a local project.

## Daily routine

- **Pull before you start, push when a piece is done.** Small, frequent pushes keep the other PC's
  view current. People push; an agent pushes only when asked.
- **Commit by exact pathspec** (`.claude/critical-rules.txt`). A folder is also a pathspec.
- **No stash, no "discard all"**, from agents or from a Git app. Agents on the same PC share one
  working tree, so a stash takes their unfinished work too. In a Git app, select the files to commit
  and turn off any "stash before pull/commit" option. A dropped stash stays recoverable for about
  two weeks: `git fsck --unreachable --no-reflogs | grep commit`, then `git show -s <sha>` each and
  look for `WIP on`.
- **Binary files do not merge.** For a binary asset changed on both PCs, Git keeps one whole side.
  Tell the other person before editing a shared binary.
- **Hub pages** (`wiki/index.md`, `.claude/skills/README.md`) are edited from both PCs. When
  resolving, keep both sides' entries.
- **Skill mirror:** resolve a conflict in `.claude/skills/` only, then `scripts/sync-agent-skills.sh`
  regenerates `.agents/skills/` and `.codex/agents/`. Never hand-resolve both copies.

## Machine-contract change log

A change here needs action on every other PC after its next pull. Keep the old behavior working, or
make the failure say exactly what to run. Newest first.

| Date | Change | What each PC does |
|---|---|---|
| _(none yet)_ | | |
