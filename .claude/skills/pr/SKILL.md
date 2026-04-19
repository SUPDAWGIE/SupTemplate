---
name: pr
description: "Generate a pull request description from the branch diff, then open the PR after user confirmation."
argument-hint: "[optional: base branch, defaults to main]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/pr [base-branch]`:

## Phase 1: Resolve base

- If arg provided, use it
- Else default to `main` (fall back to `master`, then `develop`)

## Phase 2: Check branch state

```bash
git rev-parse --abbrev-ref HEAD          # current branch
git status --short                         # uncommitted changes?
git log --oneline <base>..HEAD             # commits ahead of base
git diff --stat <base>...HEAD              # shape of the diff
```

- If current branch equals base, report and exit
- If uncommitted changes exist, ask the user: commit first, stash, or proceed with only committed changes
- If zero commits ahead, report and exit

## Phase 3: Read the full diff

```bash
git diff <base>...HEAD
```

Read end-to-end. Skim for:
- Themes (what was the work about?)
- Breaking changes
- New public APIs
- Migrations / schema changes
- Config or env changes
- Test additions

## Phase 4: Draft the PR

### Title (<70 chars)

Short, imperative, conventional-commit flavour:
- `feat(auth): add session token refresh`
- `fix(api): handle null user in middleware`

### Body

```markdown
## Summary
<1-3 bullet points: what changed and why>

## Changes
- <bullet list of notable edits, grouped by area>

## Breaking changes
<none, or list them>

## Test plan
- [ ] <specific thing to verify>
- [ ] <another>

## Rollback
<how to revert if this goes wrong>

## Related
<links to issues, design docs, wiki pages>
```

## Phase 5: Confirm and open

Show the draft to the user. On confirmation:

```bash
# Push the branch if needed
git push -u origin HEAD

# Open PR via gh CLI
gh pr create --base <base> --title "<title>" --body "$(cat <<'EOF'
<body>
EOF
)"
```

If `gh` isn't installed, print the title+body and direct the user to open the PR manually.

## Phase 6: Report

- PR URL (from `gh pr create` output)
- Next step (typically: request review, assign, label)

---

## Rules

- **No force-push.** If the branch has been pushed and needs changes, amend locally and use `git push --force-with-lease` only if the user confirms
- **No secrets.** Scan the diff for credentials before drafting
- **Honest test plan.** Don't generate plausible-sounding test items; base them on the actual diff
- **Link the design doc.** If there's a `wiki/features/<name>/design.md`, link it in "Related"
- **Match commit style.** The PR title should match the commit convention used in the repo
