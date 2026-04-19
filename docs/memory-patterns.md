# Memory patterns

The template has THREE memory surfaces, each for different lifetimes. Knowing which goes where prevents noise and drift.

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
- Reading it on session start (via the `session-start.sh` hook)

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

- Design decision made
- File created / major edit committed
- Build passed / failed (if it matters for the task)
- Test suite result (if it's a milestone)
- Blocker discovered

### What NOT to put here

- Random chatter — session state is for milestones
- Long narrative — one sentence per bullet
- Code — paste to a file or a scratch note
- Anything the commit log will capture adequately

---

## Project memory — team-shared, committed

Everything in the repo. Divided by purpose:

| File / folder | What it holds |
|---|---|
| `CLAUDE.md` | Entry point — reading order, conventions, `@`-imports |
| `.claude/rules/*.md` | Scoped coding standards |
| `.claude/agents/*.md` | Specialist personas |
| `.claude/skills/<name>/SKILL.md` | Slash-command workflows |
| `wiki/architecture/` | ADRs |
| `wiki/features/` | Feature designs |
| `wiki/<domain>/` | Domain knowledge |
| `wiki/concepts/` | Cross-cutting patterns |

This is the **shared** context layer. Any team member's Claude session reads these automatically.

---

## User memory — personal, not committed

Lives at `~/.claude/projects/<path-hash>/memory/`. Run:

```bash
./scripts/memory-path.sh
```

…to resolve the exact path on your OS.

### What to put there

- **Personal preferences**: "I like terse output", "I use pytest not unittest"
- **Per-project habits**: "On this project, the convention is to run X before Y"
- **Recurring gotchas you hit**: "The `foo()` function returns null on edge case X — I forget every time"
- **External tooling**: "This project uses a local script at `~/tools/deploy.sh`"

### What NOT to put there

- Team conventions — those go in the committed `.claude/rules/`
- Architecture / design — those go in `wiki/`
- Ephemeral tasks — those go in `production/session-state/active.md`

### Layout

```
~/.claude/projects/<path-hash>/memory/
├── MEMORY.md                         ← index; lists the files
├── project-specific-config.md
├── workflow-preferences.md
├── external-tooling.md
└── critical-gotchas.md
```

See `memory/MEMORY.md` in THIS repo for an example layout (just a reference — copy to the real location to use).

---

## Decision tree

> I have a fact about this project. Where do I write it?

**Is it temporary (about today's task)?**
→ `production/session-state/active.md`

**Is it a team-shared convention or architecture?**
→ Somewhere in the repo: `.claude/rules/`, `wiki/architecture/`, `wiki/<domain>/`, `CLAUDE.md`

**Is it personal / workflow-specific to me?**
→ User memory: `~/.claude/projects/<path-hash>/memory/<topic>.md`

---

## Anti-patterns

### Treating conversation as memory

Conversations are ephemeral. The message you sent 50 turns ago may have been compacted out. Write to files at milestones.

### Session-state file overflowing

If `active.md` is a thousand lines long, something's wrong. Archive old tasks via the `session-stop.sh` hook (it writes to `production/session-logs/`) and keep `active.md` focused on THIS task.

### Cross-contamination

- Team conventions creeping into user memory → they should be in `.claude/rules/` so everyone gets them
- Personal preferences creeping into `.claude/rules/` → annoys everyone else

### Not using memory at all

If you find yourself explaining the same gotcha every time you open a session, write it down. That's what memory is for.

---

## Related

- `.claude/docs/context-management.md` — the broader context philosophy
- `memory/README.md` — user-memory docs (in this repo, for reference)
- `scripts/memory-path.sh` — resolves your OS-specific memory path
