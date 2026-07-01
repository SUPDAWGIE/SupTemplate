---
name: sup-test-coverage-delta
description: "Find recently-changed source files without corresponding tests. Reports gaps."
argument-hint: "[optional: since-ref, default: last commit]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-test-coverage-delta [since-ref]`:

## Phase 1: Resolve range

- No arg: last commit (`HEAD~1..HEAD`)
- Arg given: use as base ref for diff

## Phase 2: List changed source files

```bash
git diff --name-only <since-ref>..HEAD
```

Filter to source files (by extension, configurable):

Default extensions: `.ts .tsx .js .jsx .py .rs .go .java .rb .php .cs .swift .kt`

## Phase 3: Determine test-location convention

Read `.claude/rules/tests.md` for the convention. Common patterns:

- **Sibling**: `src/foo.ts` → `src/foo.test.ts`
- **Mirror tree**: `src/foo.ts` → `tests/foo.test.ts`
- **Mirror tree with prefix**: `src/foo.py` → `tests/test_foo.py`
- **Go-style**: `foo.go` → `foo_test.go` (same dir)
- **Rust-style**: `src/foo.rs` → `src/foo.rs` contains `#[cfg(test)]` block

If `.claude/rules/tests.md` doesn't specify, ask the user.

## Phase 4: For each changed source file, check for a test file

For each file, compute candidate test paths using the convention. Check existence.

## Phase 5: Report

```
Test Coverage Delta — <since-ref>..HEAD

Changed source files: <N>
With tests: <X>
Without tests: <Y>

### Uncovered changes

| File | Last changed | Suggested test path |
|---|---|---|
| src/auth/session.ts | 2 days ago | tests/auth/session.test.ts |
| src/api/users.ts   | 1 day ago  | tests/api/users.test.ts |
```

If all changes are covered:

```
Test Coverage Delta — <since-ref>..HEAD: all <N> changed files have tests.
```

## Phase 6: Offer follow-up

For uncovered files, offer to:
- Dispatch `test-automation` agent to draft tests
- Create skeleton test files with TODO markers

Don't auto-generate tests without user confirmation.

---

## Rules

- **Don't claim a test exists without checking.** Verify with `ls` / `Glob` — don't infer
- **Match the project's convention.** If `.claude/rules/tests.md` says `tests/` tree, use it. If co-located, use that
- **Changed ≠ needs new test.** A docstring edit doesn't need a new test. Be smart about triage
- **Coverage is a floor, not a ceiling.** A file with tests might still have uncovered branches. This skill only checks file-level presence, not branch-level coverage
