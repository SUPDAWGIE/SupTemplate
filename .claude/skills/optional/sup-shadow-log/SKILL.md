---
name: sup-shadow-log
description: "Show recent Claude-shadow commits grouped by day. Requires the claude-shadow-commit hook to be enabled (see extras/shadow-branch.md)."
argument-hint: "[optional: N days back, default: 7]"
allowed-tools: Read, Bash
---

When invoked as `/sup-shadow-log [days]`:

## Phase 0: Preflight

Check the shadow branch exists:

```bash
git rev-parse -q --verify refs/heads/claude-shadow >/dev/null 2>&1
```

If not, report:

> Shadow branch not initialized. Enable the hook per `extras/shadow-branch.md`, then make an edit to seed the branch.

And exit.

## Phase 1: Resolve range

- Default: last 7 days
- Arg provided: parse as integer days

## Phase 2: Query

```bash
git log refs/heads/claude-shadow --since="${DAYS} days ago" \
  --pretty=format:'%h|%ai|%s' --name-only
```

## Phase 3: Group by day

Parse commits, group by date. Per day, report:
- Date
- Commit count
- Files touched (unique, sorted)

## Phase 4: Report

```
Claude Shadow — last <N> days

2026-04-18  (5 commits, 12 files)
  - src/auth/session.ts
  - src/auth/middleware.ts
  - tests/auth/session.test.ts
  - docs/authentication.md
  - ...

2026-04-17  (3 commits, 4 files)
  - ...
```

Short summary line at the end:

```
Total: <X> commits over <Y> days across <Z> unique files.
```

## Phase 5: Next steps

Remind the user:

> Review in your git UI: Branches → `claude-shadow`
> Per-file revert: right-click → Git → Show History → Get
> Realign after rebase: `/sup-shadow-reset`

---

## Rules

- **Read-only.** Never modify the shadow branch from this skill
- **Gate on existence.** If the branch doesn't exist, don't error out — guide the user to enable
- **Don't paste commit diffs.** Just filenames. User opens the UI for diff review
