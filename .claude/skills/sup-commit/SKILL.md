---
name: sup-commit
description: "Use when the user wants this task's changes committed with a conventional-commit message, e.g. \"commit this\", \"write a commit message\". Commits only the task's exact files, after the user confirms the draft. For a pull request use /sup-pr."
argument-hint: "[optional: type override, e.g. 'fix' or 'docs']"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-commit [type-override]`:

Parallel sessions on one checkout share the working tree AND the git index, so this skill never
commits "what is staged". It commits an explicit list of this task's FILES, with the pathspec on the
`commit` itself (the git invariants in `.claude/critical-rules.txt`). `git add <files> && git commit`
is NOT commit-by-pathspec: it is pathspec'd on the add and bare on the commit, so it sweeps whatever a
sibling session has staged.

## Phase 1: Establish the commit set

List the exact files this task wrote (the task record, the user's list, your own edits this session).
A directory is a pathspec too and sweeps a sibling's edits beneath it, so list files, not folders.
Include both paths of a rename and any deleted file.

```bash
git status --short -- <file>...
git diff --cached --name-only        # staged by someone else? leave it alone, never unstage it
```

- Drop listed files that show no change; never add a file you did not write.
- If nothing remains, report and exit.
- Note which files are new (untracked): they need `git add -N` in Phase 6, and only there, so a
  declined draft leaves nothing in the shared index.
- Two cases need the temp-index commit in Phase 6 instead: a file to stop tracking but keep on disk
  (`git commit -- <file>` silently re-adds it from the working tree), and a file that also carries a
  sibling's uncommitted hunks when only yours may enter HEAD.

## Phase 2: Read the diff

```bash
git diff -- <file>...
```

`git diff` does not show untracked files: read each new file in full. Don't commit from filenames
alone; read what changed.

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

If the diff spans multiple types (e.g. `feat + test`), prefer the primary intent. If genuinely split,
suggest splitting it: commit one logical slice at a time by listing only that slice's files.

## Phase 4: Determine scope (optional)

Look at the changed paths. If they cluster under one module/subsystem, use it as the scope:
`feat(auth):`, `fix(api):`, `docs(wiki):`, `chore(claude):` for agent/skill/hook/rule infrastructure.

## Phase 5: Draft the message

```
<type>(<scope>): <subject under 72 chars, imperative mood, no period>

<optional body — wrap at 72 chars, focus on WHY>

<optional footer — BREAKING CHANGE, Fixes #, then the trace trailers>
```

### Design-doc trace trailers (optional)

When a commit implements part of a `docs/tasks/<name>/design.md`, add trace trailers so the
design-doc -> commit link is greppable with zero external tooling (the completion ledger from
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md)). Place them last in the
footer:

```
Spec: <name>            # the docs/tasks/<name>/ slug this commit advances
AC: <ac-id>             # one line per acceptance criterion this commit satisfies (repeatable)
Fix: <date>-<short>     # for a landed /sup-diagnose fix, the _fixes/<...> record
```

The `AC` trailer makes the commit behind a criterion greppable. It is not the proof that the criterion
holds: that is the passing check and, for a substantial delivery, blind acceptance against the brief
(`development-workflow.md` §8). `/sup-pr` reconstructs the build history via `git log --grep Spec`.
Omit the trailers for a commit that touches no spec (a chore, a pure tooling/docs edit).

Show the draft and the exact file list to the user for confirmation.

## Phase 6: Commit

If the user confirms, register the new files (intent-to-add stages no content), then commit the
Phase 1 files with the pathspec on the commit, and verify in the same `&&` chain (on its own line
`git show` can print a sibling's newer commit and read as yours). `--literal-pathspecs` stops a name
such as `a[1].txt` from also matching `a1.txt`:

```bash
git --literal-pathspecs add -N -- <new-file>...
git --literal-pathspecs commit -F - -- <file>... <<'EOF' && git show --stat HEAD
<drafted message>
EOF
```

If a commit hook fails: read its output, fix the cause, and rerun the same pathspec commit. Create a
NEW commit (not `--amend`) unless the user asked for amend.

### Temp-index commit (untrack a file, or commit only your hunks)

Build the commit in a private index, so the shared one is never staged through. Run it as ONE script:
a sibling's commit between reading HEAD and `update-ref` would otherwise be silently reverted, and
`update-ref` with the old value refuses in that case.

```bash
IDX="<scratch>/commit.index" && OLD=$(git rev-parse HEAD) &&
GIT_INDEX_FILE="$IDX" git read-tree "$OLD" &&
GIT_INDEX_FILE="$IDX" git add -- <your-file>... &&          # or: update-index --cacheinfo for a split blob built from $OLD
GIT_INDEX_FILE="$IDX" git rm -q --cached -- <untracked-file>... &&
NEW=$(git commit-tree "$(GIT_INDEX_FILE="$IDX" git write-tree)" -p "$OLD" -F <message-file>) &&
git update-ref HEAD "$NEW" "$OLD" &&
git reset -q HEAD -- <untracked-file>... <your-file>... &&  # resync the shared index to the new HEAD
git show --stat HEAD
```

Keep every step on the `&&` chain (`set -e` is ignored inside an `&&` list): if `update-ref` refuses,
nothing was committed and the shared index is untouched, so rebuild from the new HEAD. Without the
`reset` step the shared index still holds the old blobs, `git diff --cached` shows your change
reversed, and a sibling's bare commit would undo it (`git rm --cached` is no substitute: it refuses a
file edited since). For a split blob, also check that `git diff -U0 HEAD~1 HEAD -- <path>` holds only
your hunks.

### `index.lock` exists

Another git process may be live. Retry with a bounded backoff. The lock is stale only if no git
process is running (`ps` / `tasklist`) AND its mtime and size stay unchanged across the wait; then
move it aside (never delete it) and record that you did. `python scripts/git_index_lock.py
clear-if-stale` performs exactly that; exit 1 means the lock is live, so retry later. A Git GUI that
polls keeps short-lived git processes alive: close it before judging.

### Message text on Windows

Write the message through a heredoc in the Bash tool or a file from the Write tool. A message piped from
PowerShell 5.1 (`... | git commit -F -`) gains a BOM and CRLF; the `validate-bash.sh` hook blocks that
shape.

## Phase 7: Verify

The chained `git show --stat HEAD` must list exactly the Phase 1 files. If it lists anything else,
stop and report; `git reset --soft HEAD~1` returns everyone's work to the index untouched.

Report: commit SHA + short message. One line.

---

## Rules

- **Don't commit without confirmation.** The draft is a proposal, not a fait accompli
- **Pathspec on the commit, files not folders.** Never a bare `git commit`, never `git add -A` / `git add .`
- **No secrets.** If the diff contains anything that looks like a credential, stop and warn
- **Atomic commits.** One logical change per commit. Suggest a split if the diff is doing too much
- **Imperative mood.** "add X", not "added X" or "adds X"
- **Subject under 72 chars.** Body for detail
- **Focus body on WHY.** The diff shows WHAT
- **Don't amend.** Create a new commit unless the user explicitly asks for `--amend`
- **Don't skip hooks.** If a pre-commit hook fails, fix the root cause. Never `--no-verify` without authorization
- **Never stash or bulk-discard.** `git stash`, `git checkout -- .`, `git restore .` and `git reset --hard` take every session's uncommitted work
- **Committing is not publishing.** Pushing stays a separate authorization (`/sup-pr`)
- **No AI attribution** unless `.claude/rules/commits.md` says this project wants it
