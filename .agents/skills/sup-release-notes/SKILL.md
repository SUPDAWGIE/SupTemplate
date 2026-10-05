---
name: sup-release-notes
description: "Use when the user wants to produce release notes from git history since the last tag, grouped by conventional-commit type."
argument-hint: "[optional: since-ref, default: last tag]"
allowed-tools: Read, Grep, Glob, Bash, Write
---

When invoked as `/sup-release-notes [since-ref]`:

## Phase 1: Determine range

```bash
# Default: last annotated tag → HEAD
SINCE=$(git describe --tags --abbrev=0 2>/dev/null)
[ -z "$SINCE" ] && SINCE=$(git rev-list --max-parents=0 HEAD)
```

If the user provided a ref, use it.

## Phase 2: Collect commits

```bash
git log --pretty=format:'%h|%s|%b|%an' <SINCE>..HEAD
```

Read the log. Group commits by conventional-commit type (from `.claude/rules/commits.md`):

- `feat` → "Added"
- `fix` → "Fixed"
- `perf` → "Performance"
- `refactor` → "Refactored"
- `docs` → "Documentation"
- `test` → "Tests"
- `chore` → "Chores" (include only if notable)
- `style` → (skip, usually not user-facing)
- `revert` → "Reverted"
- unparseable → "Other"

## Phase 3: Draft the release notes

```markdown
## [Next version] — <date>

### Added
- <short description> (<commit-sha>)

### Fixed
- <short description> (<commit-sha>)

### Breaking changes
<none, or list them — look for `BREAKING CHANGE:` footers>

### Performance
- <description>

### Contributors
- @<author1>, @<author2>
```

### Rules for distilling commit subjects

- Drop the `type(scope):` prefix; keep the subject
- Rewrite in user-facing language: "add session token refresh" → "Session tokens now auto-refresh"
- Merge redundant commits: "fix: typo in README" + "fix: another typo" → "Fix typos in docs"
- Drop commits of type `style` or trivial `chore` unless the user asks for a verbose log
- Preserve attribution: include commit SHA so reviewers can dig in

## Phase 4: Update CHANGELOG.md

If `CHANGELOG.md` exists at the repo root (common convention), prepend the new entry above the previous version.

Follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format if that's what the repo uses; match the existing style otherwise.

## Phase 5: Report

Show the rendered notes to the user. Ask before writing to `CHANGELOG.md`. Suggest next steps (tag the release, push, open a release PR).

---

## Rules

- **Don't invent features.** If a commit message is cryptic, quote it verbatim with a "needs review" marker rather than guess
- **Breaking changes get special treatment.** Look for `BREAKING CHANGE:` footers AND for `!` in the type (e.g. `feat!:`). Flag them loudly
- **Keep it readable.** Users read release notes on release day, not during development. Optimize for skimming
- **Cite commits.** Each bullet should have a SHA for traceability
- **Don't auto-tag.** Creating a git tag is a decision; just prepare the notes
