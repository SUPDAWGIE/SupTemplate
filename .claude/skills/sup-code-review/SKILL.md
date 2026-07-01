---
name: sup-code-review
description: "Use when the user wants changed/staged code, or a specific file or PR, reviewed for correctness, error handling, resource safety, thread safety, naming, and performance. Produces a severity-ranked review. For a commit message use /sup-commit."
argument-hint: "[optional: specific file, path glob, or PR to review]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-code-review [optional file/scope]`:

## Phase 1: Scope

Determine what to review:

- A specific file/glob/PR was provided → review that
- No arg → staged changes (`git diff --cached --name-only`), else the working tree (`git diff --name-only HEAD`)

If nothing to review, report and exit.

## Phase 2: Read files

Read each file in full. Don't review from the diff alone — you need surrounding context.

For large changes (>10 files), group by directory and review one group at a time.

## Phase 3: Apply the checks

Review each file against these **language-agnostic categories**. **Customize these checks for
`[PRIMARY_LANGUAGE]` in this skill** — add the idioms, footguns, and framework rules that matter for
your stack (memory model, concurrency primitives, error-handling convention, packaging/shipping
constraints), and delete categories that don't apply.

### Correctness
- Does the code do what its docstring/comment says?
- Edge cases: empty, null, zero, negative, overflow, boundary, concurrent
- Off-by-one / fencepost bugs
- Logic that duplicated another path and could drift

### Error handling
- Failures graceful (surfaced + fallback) or silent?
- Are errors swallowed, or re-raised with context?
- Input validation at the boundary
- Partial-failure / cleanup-on-error paths

### Resource & memory safety
- Every acquire has a release (files, handles, locks, connections, allocations)
- No leaks on the error path
- Lifetime/ownership clear; no use-after-free / dangling reference (per `[PRIMARY_LANGUAGE]`'s model)
- Long-lived references don't pin more than intended

### Thread safety
- Shared mutable state guarded (lock / atomic / single-owner)
- No data races; no cross-thread calls into thread-affined APIs (UI, etc.)
- Initialization-order and re-entrancy hazards

### Naming & conventions
- Names accurately describe purpose; follow the project convention (prefixes, casing)
- No dead code, no commented-out blocks
- Comments explain *why*, not *what*
- Logging uses the project's category/format (`[LOG_CATEGORY_PREFIX]`)

### Performance
- Hot paths: loops, high-frequency callbacks — allocations moved out?
- N+1 / repeated work that could be batched or cached (with correct invalidation)
- Unnecessary async / sync overhead
- Data-structure fit for the access pattern

### Test coverage
- Tests for the change? Happy path AND failure paths?
- Any new public API without a test?

## Phase 4: Report

```
## Code Review: <scope>

### Critical (blocking — crash, data loss, security, ship-break)
1. path/to/file.ext:123 — <issue> — <fix>

### Warnings (violates a convention or may cause a bug)
1. path/to/file.ext:45 — <issue> — <fix>

### Suggestions (optional improvement / nit)
1. path/to/file.ext:67 — <issue> — <fix>

### Passes
- Thread safety: OK
- Resource safety: OK
- [etc.]

### Verdict: APPROVE | APPROVE WITH CHANGES | RETHINK
```

Severity:
- **Critical**: will cause a crash, a ship/build failure, data loss, or a security hole
- **Warning**: violates a project convention or may cause a bug
- **Suggestion**: optional improvement

If the verdict is not APPROVE, the reviewer does not commit on the author's behalf.

## Phase 5: Update session state

If this review is a milestone, append one line to `production/session-state/active.md`:
- `[x] Reviewed <scope> — <verdict>, <N> critical issues`

---

## Rules

- **Cite file:line always.** "in the handler" is useless; `src/api/handlers.ext:42` is actionable
- **Every issue needs a fix.** "This is bad" without "do this instead" is grumbling, not review
- **Severity ordering is meaningful.** Critical blocks merge; Warning is pressure; Suggestion is polite
- **No hallucinated issues.** Only flag what the code shows. If uncertain, phrase as "Verify: does X handle Y?"
- **Reference rules, don't restate them.** `"Violates .claude/rules/<lang>.md"` beats re-explaining the rule
