# Test discipline

Rules for writing and running tests in this project. Applies across all test code.

---

## Where tests live

Every language has its convention. **Document yours** at the top of this file or in a separate `.claude/rules/tests-[LANGUAGE].md`. Examples:

- Python: `tests/` or `test_*.py` siblings
- JavaScript / TypeScript: `__tests__/`, `test/`, or `*.test.ts` siblings
- Rust: `tests/` + inline `#[cfg(test)]`
- Go: `_test.go` siblings
- Java: `src/test/java/`
- C++: project-specific test module

Pick one convention per repo and stick to it.

---

## Naming

- Test files mirror the file under test: `foo.ts` → `foo.test.ts`
- Test names describe **what** is being tested, not **how**:
  - ✅ `it("returns empty array when input is null")`
  - ❌ `it("test null input")`
- Group related assertions with `describe` (or your framework's equivalent).

---

## Structure: AAA

Each test has three acts:

1. **Arrange** — set up state
2. **Act** — invoke the thing under test
3. **Assert** — verify the outcome

One assertion per test is ideal but not dogma. Multiple assertions for a single Act are fine when they check different facets of the same outcome.

---

## What to test

- **Happy path.** The function does what it says when given valid input.
- **Failure paths.** What does it do on invalid input? On dependency failure?
- **Edge cases.** Empty input, boundary values, null/undefined, duplicates.
- **Regression tests.** When you fix a bug, add a test that would have caught it.

---

## What not to test

- Internal implementation details that change as you refactor. Test behaviour, not structure.
- Framework/library code. Trust your dependencies.
- Trivial getters and setters. Waste of both test and reading time.

---

## Flaky tests

A test that fails intermittently is worse than no test. When you find one:

1. Reproduce it (run the suite several times).
2. Quarantine it (skip or mark flaky) — do not let it block CI.
3. Fix the root cause (usually timing, shared state, or ordering).
4. Re-enable when reliable.

Never `sleep()` to fix a flaky test. That's treating the symptom.

---

## Fixtures & secrets

- **Never commit real credentials.** Use placeholder values or environment variables.
- **Clean up after yourself.** Tests that create files, DB rows, or subprocesses must remove them in an `after`/`teardown` hook.
- **Isolated state.** Each test should be runnable in any order. Don't rely on test A running before test B.

---

## Running tests

`[TEST_COMMAND]` runs the test suite. See `.claude/rules/build.md` for the exact invocation and any flags for coverage, parallelism, or specific tests.

---

## Coverage

Track coverage but don't worship the number. 80% of useful tests beats 100% of contrived ones. Tools like `/test-coverage-delta` (optional skill) help identify recently-changed code without tests — start there.
