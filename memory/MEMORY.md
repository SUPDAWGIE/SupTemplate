# Memory Index

Persistent memory index. Each bullet links to a topic file in this same folder.

> **This file is an example.** Your real memory lives in the user-scoped Claude directory — run `./scripts/memory-path.sh` to find it. Copy this file there as a starting point.

---

<!-- Example entries — delete these and start your own as you work -->

- [Project-Specific Config Preferences](example_config_preferences.md) — how this project differs from defaults: build flags, test filters, common gotchas
- [Workflow Preferences](example_workflow_preferences.md) — response style, tool preferences, delegation patterns
- [External Tooling](example_external_tooling.md) — local tools, scripts, CLI aliases this project relies on
- [Critical Gotchas](example_critical_gotchas.md) — traps that burn you repeatedly — write them here so you don't fall in again

---

## How to add a memory

1. Create `memory/<topic>.md` (short-kebab-case name)
2. Add a bullet here linking to it
3. Write the contents — short, scannable, with concrete examples

---

## What belongs in memory vs. the wiki

| Content | Memory | Wiki |
|---|---|---|
| "This project uses npm, not yarn" | ✅ | — |
| "Authentication system design" | — | ✅ `wiki/architecture/` |
| "I prefer terse output style" | ✅ | — |
| "Database migration checklist" | — | ✅ `wiki/notes/` |
| "This one gotcha burns me every time I touch module X" | ✅ | ✅ also document in `wiki/concepts/` if others hit it |
| "Claude Code hooks configuration" | ✅ | — |

Memory is **personal + per-project**. The wiki is **shared + canonical**.
