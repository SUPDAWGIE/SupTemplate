---
name: sup-commit
description: "Use when the user wants to commit staged changes with a conventional-commit message, e.g. \"commit this\", \"write a commit message\". Drafts the message and commits only after the user confirms. For a pull request use /sup-pr."
argument-hint: "[optional: type override, e.g. 'fix' or 'docs']"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-commit [type-override]`:

## Phase 1: Check state

```bash
git status --short
git diff --cached --stat
```

- If nothing is staged, report and exit
- If working tree has unstaged changes, note them but don't block

## Phase 2: Read the diff

```bash
git diff --cached
```

Read it end-to-end. Don't commit from filenames alone — read what changed.

## Phase 3: Classify the change

Assign a commit type per `.claude/rules/commits.md`:

| Type | When |
|---|---|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `refactor` | Code change without behaviour change |
| `perf` | Performance improvement |
| `test` | Test additions / corrections |
| `chore` | Tooling, build, dependencies |
| `style` | Formatting / whitespace |
| `revert` | Revert of a previous commit |

If the user passed a type override, use it.

If the diff spans multiple types (e.g. `feat + test`), prefer the primary intent. If genuinely split, suggest the user split the commit (`git reset`, stage one logical slice at a time).

## Phase 4: Determine scope (optional)

Look at the changed paths. If they cluster under one module/subsystem, use it as the scope: `feat(auth):`, `fix(api):`.

## Phase 5: Draft the message

```
<type>(<scope>): <subject under 72 chars, imperative mood, no period>

<optional body — wrap at 72 chars, focus on WHY>

<optional footer — BREAKING CHANGE, Fixes #, Co-authored-by, then the trace trailers>
```

### Design-doc trace trailers (optional, after `Co-authored-by`)

When a commit implements part of a `docs/tasks/<name>/design.md`, add trace trailers so the
design-doc -> commit link is greppable with zero external tooling (the completion ledger from
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md)). Place them LAST, after
the `Co-authored-by` line:

```
Spec: <name>            # the docs/tasks/<name>/ slug this commit advances
AC: <ac-id>             # one line per acceptance criterion this commit satisfies (repeatable)
Fix: <date>-<short>     # for a landed /sup-diagnose fix, the _fixes/<...> record
```

An AC is *proven satisfied* exactly when its id appears in BOTH the design doc AND an `AC` trailer
backed by a passing test/check. `/sup-pr` reconstructs the build history via `git log --grep Spec`.
Omit the trailers for a commit that touches no spec (a chore, a pure tooling/docs edit).

Show the draft to the user for confirmation.

## Phase 6: Commit

If user confirms:

```bash
git commit -m "$(cat <<'EOF'
<drafted message>
EOF
)"
```

If the commit hook fails (pre-commit, husky, etc.):
- Read the hook output
- Fix the issue
- Re-stage if needed
- Create a NEW commit (not `--amend`) unless the user asked for amend

## Phase 7: Verify

```bash
git status
git log -1
```

Report: commit SHA + short message. One line.

---

## Rules

- **Don't commit without confirmation.** The draft is a proposal, not a fait accompli
- **No secrets.** If the diff contains anything that looks like a credential, stop and warn
- **Atomic commits.** One logical change per commit. Suggest split if the diff is doing too much
- **Imperative mood.** "add X", not "added X" or "adds X"
- **Subject under 72 chars.** Body for detail
- **Focus body on WHY.** The diff shows WHAT
- **Don't amend.** Create a new commit unless the user explicitly asks for `--amend`
- **Don't skip hooks.** If a pre-commit hook fails, fix the root cause. Never `--no-verify` without authorization
- **AI attribution.** If this is co-authored with Claude, add a `Co-authored-by` footer per `.claude/rules/commits.md`
