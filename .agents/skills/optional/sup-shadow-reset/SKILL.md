---
name: sup-shadow-reset
description: "Reset refs/heads/claude-shadow to current HEAD. Use after a rebase/merge where the shadow branch drifted."
argument-hint: ""
allowed-tools: Read, Bash
---

When invoked as `/sup-shadow-reset`:

## Phase 1: Preflight

```bash
git rev-parse -q --verify refs/heads/claude-shadow
```

If no shadow branch, report: "No shadow branch exists. Nothing to reset." Exit.

## Phase 2: Show what would be discarded

```bash
git log refs/heads/claude-shadow --not HEAD --oneline | head -20
git rev-list --count refs/heads/claude-shadow ^HEAD
```

Report:

```
Shadow branch is <N> commits ahead of HEAD.
Commits that will be discarded:
  <hash> <subject>
  <hash> <subject>
  ...
```

If `<N>` is 0, report "Shadow is already aligned with HEAD. Nothing to do." Exit.

## Phase 3: Confirm

Ask the user:

> Reset `refs/heads/claude-shadow` to current HEAD? This discards <N> commits. (y/N)

Default NO. Do not proceed without explicit 'y' or 'yes'.

## Phase 4: Reset

```bash
git update-ref refs/heads/claude-shadow HEAD
```

## Phase 5: Verify

```bash
git rev-parse refs/heads/claude-shadow
git rev-parse HEAD
```

Confirm both SHAs match. Report:

```
Shadow branch aligned with HEAD (<sha>).
Future Claude edits will commit on top of this.
```

---

## Rules

- **Always preview before reset.** The user must see what's being discarded
- **Require explicit confirmation.** Don't proceed on empty input or ambiguous answers
- **Don't delete the branch.** Just move the ref. `refs/heads/claude-shadow` should continue to exist after reset
- **Read-only if aligned.** If shadow is already at HEAD, don't touch it
