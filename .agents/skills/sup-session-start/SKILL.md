---
name: sup-session-start
description: "Use when the user wants a session-start context briefing: a concise summary of session state, git status, active tasks, and recent changes at the start of a session."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-session-start`:

## Phase 1: Read session state

Read `production/session-state/active.md`. This is the primary memory anchor.

- If it has a real task (not "(idle)"), summarize: what feature, what step, what's next
- If idle or template, note "no prior session state"

## Phase 2: Git status

```bash
git status --short
git log --oneline -5
git diff --stat
```

Report:
- Branch name
- Uncommitted changes (count)
- Recent commits (last 5, one-line)

## Phase 3: Active tasks

If `docs/tasks/` exists (one folder per active task):

```bash
find docs/tasks -mindepth 1 -maxdepth 1 -type d
```

Count and list by name. If >10, just count.

## Phase 4: Assemble briefing

Output ≤15 lines:

```
Session Briefing
----------------
Branch: <branch>  |  Uncommitted: <count> files
Last session: <feature/task from active.md, or "none">

Resume from: <next step from active.md, or "fresh session">

Active features: <count>  |  Latest commit: <1-liner>
```

Do NOT print the full `active.md` — just the actionable summary. User can read the file if they need details.

## Phase 5: Idle detection

If the session state is "(idle)", leave it — the user will update it with their first task.

---

## Rules

- Keep it short; this fires at the start of every session
- If no wiki, no git repo, or no state file: skip those sections silently, don't error
