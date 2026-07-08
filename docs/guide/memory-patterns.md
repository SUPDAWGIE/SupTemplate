# Memory patterns

The template has THREE memory surfaces, each for a different lifetime. Knowing which goes where prevents noise and drift.

---

## The three surfaces

| Surface | Location | Lifetime | Scope |
|---|---|---|---|
| **Session state** | `production/session-state/active.md` | This session's task | Per-project, per-task |
| **Project memory** | Committed files (`CLAUDE.md`, `.claude/rules/`, `wiki/`, `README.md`) | Across sessions, across people | Per-project, team-wide |
| **User memory** | `~/.claude/projects/<path-hash>/memory/` | Across sessions, one person | Per-project, per-developer |

---

## Session state — the most important file

`production/session-state/active.md` is your session's persistent anchor. Update it at each milestone. It survives:

- Context compaction (via the `pre-compact.sh` hook)
- `/clear`
- Session crashes
- Reading on session start (via the `session-start.sh` hook)

It's also **self-bounding**: a 24 KB cap is enforced on every session start and after every turn (`trim-active-state.sh`). When active.md overflows, the full contents are archived losslessly to `production/session-logs/active-archive.YYYY-MM.md` and the file is rewritten to its skeleton (STATUS block + the single newest `>>>` pointer + empty section headers). You never hand-trim it — append freely.

### What goes in it

```markdown
<!-- STATUS -->
Feature: <short>
Task: <what you're doing right now>
<!-- /STATUS -->

## Current Task
<1-2 paragraphs>

## Progress
- [x] Completed step
- [ ] In-flight step
- [ ] Not-yet-started step

## Key Decisions
- <decision with 1-line rationale>

## Files Being Modified
- <path>

## Next Steps
- <concrete next action>
```

The STATUS block is parsed by the statusline. Keep `Feature:` and `Task:` short.

### When to update

Design decision made · file created or major edit committed · build passed/failed (if it matters) · test-suite result (if it's a milestone) · blocker discovered.

### What NOT to put here

Random chatter · long narrative (one sentence per bullet) · code (paste to a file) · anything the commit log captures adequately.

---

## Project memory — team-shared, committed

Everything in the repo. Divided by purpose:

| File / folder | What it holds |
|---|---|
| `CLAUDE.md` | Entry point — reading order, dev flow, conventions |
| `.claude/rules/*.md` | Path-scoped coding standards |
| `.claude/critical-rules.txt` | Always-on invariants |
| `.claude/agents/*.md` | Specialist personas |
| `.claude/skills/<name>/SKILL.md` | Slash-command workflows |
| `wiki/<domain>/` | Durable domain knowledge |
| `docs/tasks/<name>/` | Working docs, task-first (feature designs, handoffs, reviews) |

This is the **shared** context layer. Any team member's Claude session reads these automatically.

---

## User memory — personal, not committed

Lives in the user-scoped Claude directory, **not** the repo. Resolve the exact path:

```bash
./scripts/memory-path.sh
```

| OS | Path |
|---|---|
| Windows (Git Bash) | `C:\Users\<user>\.claude\projects\<path-hash>\memory\` |
| macOS / Linux | `~/.claude/projects/<path-hash>/memory/` |

Claude loads these files automatically at session start. Full convention: [`memory/README.md`](../../memory/README.md).

### One file per fact, typed frontmatter

Each memory is ONE file holding ONE fact, with frontmatter:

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
| `feedback` | HOW to work (corrections + confirmed approaches) + the why | "Prefer subagents for wide reads. **Why:** keeps main context clean." |
| `project` | Ongoing work / goals / constraints NOT derivable from code or git | "Migrating to the new API by Q3; old endpoints frozen." |
| `reference` | Pointers to external resources (URLs, dashboards, tickets, local tools) | "Perf dashboard at <url>." |

### Discipline

- **One home per fact.** Don't copy a rule/wiki fact into memory — POINT to it (essence + path).
- **One fact per file.** Small, single-purpose files recall better than a wall of text.
- **Index every file.** Add a one-line pointer to `MEMORY.md` (`- [Title](file.md) — hook`).
- **Prune what's wrong.** Delete stale memories; update rather than duplicate.
- **Don't save what the repo already records** (code structure, past fixes, git history, `CLAUDE.md`).
- **Consolidate quarterly.** Merge duplicates, fix stale facts, trim the index.

### Layout

```
~/.claude/projects/<path-hash>/memory/
├── MEMORY.md                         ← index; lists every file
├── workflow-preferences.md
├── external-tooling.md
└── critical-gotchas.md
```

See `memory/MEMORY.md` in THIS repo for an example layout — a reference only; copy the pattern into the real user-scoped location to use.

---

## Decision tree

> I have a fact about this project. Where do I write it?

**Is it temporary (about today's task)?**
→ `production/session-state/active.md`

**Is it a team-shared convention or durable knowledge?**
→ In the repo: `.claude/rules/`, `.claude/critical-rules.txt`, `wiki/<domain>/`, or `CLAUDE.md`

**Is it personal / workflow-specific to me?**
→ User memory: `~/.claude/projects/<path-hash>/memory/<topic>.md`

---

## Anti-patterns

**Treating conversation as memory.** Conversations are ephemeral — the message you sent 50 turns ago may have been compacted out. Write to files at milestones.

**Session-state file overflowing.** `active.md` is capped at 24 KB and trimmed automatically (on session start and after every turn) — the full history is archived to `production/session-logs/active-archive.YYYY-MM.md` and the file is rewritten to its skeleton, so it can't run away on you. If you find it *chronically* huge mid-session, you're treating it as a scratch log rather than a checkpoint; keep it focused on THIS task and let the trim handle the rest.

**Cross-contamination.** Team conventions creeping into user memory → they belong in `.claude/rules/` so everyone gets them. Personal preferences creeping into `.claude/rules/` → they annoy everyone else.

**Not using memory at all.** If you keep re-explaining the same gotcha every session, write it down as a `feedback` memory.

---

## Related

- [`.claude/docs/context-management.md`](../../.claude/docs/context-management.md) — the file-is-memory philosophy
- [`memory/README.md`](../../memory/README.md) — user-memory convention (in this repo, for reference)
- `scripts/memory-path.sh` — resolves your OS-specific memory path
