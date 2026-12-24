---
name: sup-pr
description: "Use when the user wants to open a pull request for the current branch, e.g. \"make a PR\", \"open a PR against main\", \"raise a PR for this branch\". Drafts the PR description and opens it after confirmation. For just a commit message use /sup-commit."
argument-hint: "[optional: base branch, defaults to main]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-pr [base-branch]`:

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
- If uncommitted changes exist, ask the user: commit this task's files first (`/sup-commit`), or proceed with only committed changes. Never `git stash` or discard them: in a shared checkout they may belong to another session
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

Short, imperative, conventional-commit flavour matching the repo's commit style:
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
- [x] <check already run, with its result — e.g. [BUILD_COMMAND] passes, [TEST_COMMAND] <filter>: N passed>
- [ ] <check still to do — e.g. manual smoke test, owner-only check>

## Rollback
<how to revert if this goes wrong — usually: git revert <sha>, or disable feature flag>

## Related
<links to docs/tasks/<name>/design.md, related issues, incident/postmortem docs>
```

If the branch's commits carry `Spec:` trace trailers (see `/sup-commit`), reconstruct the design-doc link
set with `git log --grep Spec <base>..HEAD` and list them under **Related**.

## Phase 5: Confirm and open

Pushing and opening a PR is publishing, a separate authorization from committing. Show the draft
to the user and get an explicit yes for this push + PR (an earlier approval to commit does not
cover it). On confirmation:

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

- **No force-push.** If the branch has been pushed and needs changes, add a new commit. The settings deny every force-push, `--force-with-lease` included; when history really must be rewritten, give the user the command to run themselves
- **No secrets.** Scan the diff for credentials before drafting. Check whether the remote is public; if it is, also scan for private names, personal paths and internal links
- **No AI attribution** in the title or body unless `.claude/rules/commits.md` says this project wants it
- **Honest test plan.** Don't generate plausible-sounding test items; base them on the actual diff. Tick only checks that actually ran, with their result; build, automated tests, runtime checks and owner-only checks are separate items, and an owner-only check is never ticked on their behalf. Always include `[BUILD_COMMAND]` + `[TEST_COMMAND]` as verification if any code changed
- **Link the design doc.** If there's a `docs/tasks/<name>/design.md`, link it in "Related"
- **Match commit style.** The PR title should match the conventional-commit format used in the repo
- **Respect protected-branch warnings.** If a push hook warns about the target branch, heed it
