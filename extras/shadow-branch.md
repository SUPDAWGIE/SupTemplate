# Extra: Claude shadow branch

Auto-commits Claude-authored edits to a separate git branch (`refs/heads/claude-shadow`) so you can review every AI-driven change without polluting your main branch or the working index.

---

## What it does

Every time Claude uses `Edit`, `MultiEdit`, or `Write`, a PostToolUse hook:

1. Uses an isolated `GIT_INDEX_FILE` so the real index is untouched
2. Stages the changed file
3. Commits to `refs/heads/claude-shadow` with author "Claude Code <noreply@anthropic.com>"

You then review:
- **Per-session overview:** `/sup-shadow-log` skill prints recent commits
- **Browse:** git UI (Rider Alt+9 → Branches → `claude-shadow`, VS Code GitLens, `tig`, `gitk`)
- **Per-file revert:** right-click in your git UI → Show History → Get that revision
- **Realign after rebase:** `/sup-shadow-reset`

The `claude-shadow` branch never gets merged into `main` / `master`. It's a pure audit trail that runs in parallel.

---

## Why you might want it

- You're learning what Claude changes, or pairing with it for the first time
- You want the ability to revert a single Claude edit without `git reflog`
- You're in a high-trust environment (solo project) where you DON'T want to gate every edit with `Yes/No` prompts
- You want a clean separation between "human-authored history" and "AI-authored history"

---

## Why you might NOT want it

- Shared repo where `refs/heads/claude-shadow` might propagate confusingly
- You already have an approval-based workflow (code review before commit)
- Adds one commit per Claude edit — a verbose project history to navigate

---

## Prerequisites

- Git 2.13+ (for `git commit-tree` + `git read-tree` patterns used by the hook)
- A git UI that can show branches and per-file history (Rider, VS Code+GitLens, JetBrains IDEs, `tig`, `gitk`)

---

## Enable

### 1. Add to `.claude/settings.json`

In the `hooks` top-level block, add a `PostToolUse` entry:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|MultiEdit|Write",
        "hooks": [
          { "type": "command", "command": "bash .claude/hooks/optional/claude-shadow-commit.sh", "timeout": 10 }
        ]
      }
    ]
  }
}
```

The hook script already lives at `.claude/hooks/optional/claude-shadow-commit.sh` — you're just wiring it in.

### 2. Move the `sup-shadow-log` / `sup-shadow-reset` skills to the default location

```bash
mv .claude/skills/optional/sup-shadow-log   .claude/skills/
mv .claude/skills/optional/sup-shadow-reset .claude/skills/
```

(Or leave them in `optional/` and invoke with the longer path. Up to you.)

### 3. Seed the branch

Make one Claude edit. The hook fires. The branch is created.

```bash
git rev-parse refs/heads/claude-shadow
```

Should print a SHA.

### 4. Configure your git UI

Browse to the new branch and confirm you can see commits. Try:

- Rider: Alt+9 → Branches → right-click `claude-shadow` → "Show Log"
- VS Code with GitLens: Source Control panel → Branches → `claude-shadow`
- CLI: `git log --oneline refs/heads/claude-shadow`

---

## Verify it's working

1. Have Claude edit a file
2. Run `/sup-shadow-log` or `git log --oneline refs/heads/claude-shadow -5`
3. You should see a new commit authored by "Claude Code"

---

## Realign after rebase

If you rebase, merge, or otherwise rewrite `main`, the shadow branch may diverge awkwardly. Re-align:

```
/sup-shadow-reset
```

This moves `refs/heads/claude-shadow` back to current HEAD. Previous shadow commits are discarded (kept in reflog for 30 days by default).

---

## Disable

1. Remove the `PostToolUse` entry from `settings.json`
2. Optionally delete the branch: `git update-ref -d refs/heads/claude-shadow`
3. Move the skills back to `optional/` if you moved them

---

## Customize

The hook allowlists common text-file extensions. Override with env vars:

- `SHADOW_INCLUDE` — space-separated glob patterns to include

For example:

```bash
export SHADOW_INCLUDE='**/*.md **/*.json'    # only track docs + config
```

Exclusions (generated code, build artifacts, secrets dirs) are baked into the script. Edit `.claude/hooks/optional/claude-shadow-commit.sh` to customize.

---

## Related

- `.claude/hooks/optional/claude-shadow-commit.sh` — the hook script
- `.claude/skills/optional/sup-shadow-log/SKILL.md` — `/sup-shadow-log`
- `.claude/skills/optional/sup-shadow-reset/SKILL.md` — `/sup-shadow-reset`
