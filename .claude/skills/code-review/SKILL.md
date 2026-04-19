---
name: code-review
description: "Review changed files for correctness, security, performance, style, and test coverage. Run before committing or pushing."
argument-hint: "[optional: path glob, default: staged changes]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/code-review [args]`:

## Phase 1: Scope

Determine what to review:

- No arg → staged changes (`git diff --cached --name-only`)
- Glob arg → matching files
- Specific path → that file or directory

If nothing to review, report and exit.

## Phase 2: Read files

Read each file in full. Don't review from diff alone — you need surrounding context.

For large changes (>10 files), group by directory and review one group at a time.

## Phase 3: Review dimensions

Check each file against:

### Correctness
- Does the code do what its docstring/comment says?
- Edge cases: empty, null, zero, negative, overflow, concurrent
- Error paths: failures graceful or silent?
- Off-by-one, fencepost, boundary bugs

### Security
- Input validation
- Secret handling (no hardcoded keys, no logs of sensitive data)
- Injection surfaces (SQL, shell, HTML, template)
- Least privilege (file permissions, DB roles, API scopes)
- Dependency CVEs (if changed `package.json` / `requirements.txt` / etc.)

### Performance
- Hot paths (loops, high-frequency callbacks)
- Allocations in hot paths
- N+1 query patterns
- Unnecessary async overhead
- Cache invalidation correctness

### Style & conventions
- Matches `.claude/rules/` for this language/domain
- Naming follows project convention
- No dead code, no commented-out blocks
- Imports organized
- Comments explain *why*, not *what*

### Test coverage
- Are there tests for the change?
- Do they cover happy path AND failure paths?
- Any new public API without tests?

### Tech debt
- TODO / FIXME / HACK markers added (or existing ones that should be removed now)?
- Magic numbers / strings?
- Functions over ~50 lines?

## Phase 4: Report

Structured by severity:

```
## Code Review: <scope>

### MUST fix (blocking)
1. path/to/file.ext:123 — <issue> — <fix>

### SHOULD fix (strong recommendation)
1. path/to/file.ext:45 — <issue> — <fix>

### COULD fix (nice-to-have / nits)
1. path/to/file.ext:67 — <issue> — <fix>

### Verdict: APPROVE | APPROVE WITH CHANGES | RETHINK
```

If verdict is not APPROVE, the reviewer does not commit on the author's behalf.

## Phase 5: Update session state

If this review is a milestone, append one line to `production/session-state/active.md` progress:
- `[x] Reviewed <scope> — <verdict>, <N> MUST issues`

---

## Rules

- **Cite file:line always.** "in the handler function" is useless; `src/api/handlers.ts:42` is actionable
- **Every issue needs a fix.** "This is bad" without "do this" isn't review, it's grumbling
- **Severity ordering is meaningful.** MUST blocks merge. SHOULD is pressure to fix. COULD is polite
- **No hallucinated issues.** Only flag what the code shows
- **Reference rules, don't restate them.** `"Violates .claude/rules/tests.md"` beats re-explaining the rule
