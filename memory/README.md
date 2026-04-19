# Memory

Persistent, per-project memory for Claude Code.

---

## Where your actual memory lives

Claude Code stores per-project memory in the **user-scoped Claude directory**, not in your project repo. This keeps personal notes out of git, and scopes memory per developer per project.

### Resolving the path

Run:

```bash
./scripts/memory-path.sh
```

This prints the absolute path to your project's memory folder and creates it if missing.

Typical locations:

| OS | Path |
|---|---|
| Windows (Git Bash) | `C:\Users\<user>\.claude\projects\<path-hash>\memory\` |
| macOS / Linux | `~/.claude/projects/<path-hash>/memory/` |

The `<path-hash>` is derived from the absolute path of your project root.

### What goes there

- `MEMORY.md` — index file, listing the other memory files by topic
- `<topic>.md` — one file per persistent topic (config preferences, workflow habits, project-specific gotchas)

Claude loads these automatically when it starts a session in this project.

---

## Why not in the repo?

- **Not sharable.** Your memory reflects your workflow preferences, not the project's canonical state
- **Not versioned with code.** Memory evolves continuously; squashing it into commits is noise
- **Privacy.** Personal notes, partial thoughts, notes-to-self shouldn't leak to other contributors

For team-shared context, use `CLAUDE.md`, `.claude/rules/`, and the `wiki/` — those ARE committed.

---

## What THIS folder is for

`memory/MEMORY.md` in the REPO is a **template example** showing the shape your real memory might take. Use it as a reference for structure, not as the live memory store.

The real memory lives in the user-scoped directory (above).

---

## Getting started

1. Run `./scripts/memory-path.sh` to find / create your memory folder
2. Copy `memory/MEMORY.md` (from this repo) to that folder as a starting point
3. Edit as you work; Claude will read it on future sessions

Or let it grow organically:
1. In a Claude session, say "save this as a memory note: ..."
2. Claude creates the file in the user-scoped memory dir
3. Future sessions pick it up automatically

---

## Related

- [`MEMORY.md`](MEMORY.md) — example layout
- `.claude/docs/context-management.md` — the file-is-memory philosophy more broadly
- `scripts/memory-path.sh` — path resolver
