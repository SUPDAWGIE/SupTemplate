# Memory

Persistent, per-project memory for Claude Code. Each memory is ONE file holding ONE fact.

---

## Where your actual memory lives

Claude Code stores per-project memory in the **user-scoped Claude directory**, not in your project
repo. This keeps personal notes out of git and scopes memory per developer per project.

Run:

```bash
./scripts/memory-path.sh
```

This prints (and creates) the absolute path to your project's memory folder.

| OS | Path |
|---|---|
| Windows (Git Bash) | `C:\Users\<user>\.claude\projects\<path-hash>\memory\` |
| macOS / Linux | `~/.claude/projects/<path-hash>/memory/` |

Claude loads these files automatically at session start.

---

## Memory file format

Each memory is one file with frontmatter:

```markdown
---
name: <short-kebab-case-slug>
description: <one-line summary — used to decide relevance during recall>
metadata:
  type: user | feedback | project | reference
---

<the fact; for feedback/project, follow with **Why:** and **How to apply:** lines.
Link related memories with [[their-name]].>
```

The four types:

| Type | Holds | Example |
|---|---|---|
| `user` | Who the user is: role, expertise, stable preferences | "Owner is the sole developer; prefers to review before merge." |
| `feedback` | Guidance on HOW to work (corrections + confirmed approaches) + the why | "Prefer subagents for wide reads. **Why:** keeps main context clean." |
| `project` | Ongoing work / goals / constraints NOT derivable from code or git | "Migrating to the new API by Q3; old endpoints frozen." |
| `reference` | Pointers to external resources (URLs, dashboards, tickets, local tools) | "Perf dashboard at <url>." |

---

## Discipline

- **One home per fact.** Don't copy a rule/wiki fact into memory — POINT to it (essence + path).
- **One fact per file.** Small, single-purpose files recall better than a wall of text.
- **Index every file.** Add a one-line pointer to `MEMORY.md` (`- [Title](file.md) — hook`).
- **Prune what's wrong.** Delete memories that turn out stale; update rather than duplicate.
- **Don't save what the repo already records** (code structure, past fixes, git history, CLAUDE.md).
- **Consolidate quarterly.** Merge duplicates, fix stale facts, trim the index.

---

## Why not in the repo?

- **Not sharable** — memory reflects your workflow, not the project's canonical state.
- **Not versioned with code** — it evolves continuously; committing it is noise.
- **Privacy** — notes-to-self shouldn't leak to other contributors.

For team-shared context use `CLAUDE.md`, `.claude/rules/`, and the `wiki/` — those ARE committed.

---

## Related

- [`MEMORY.md`](MEMORY.md) — example index layout.
- `.claude/docs/context-management.md` — the file-is-memory philosophy more broadly.
- `scripts/memory-path.sh` — path resolver.
