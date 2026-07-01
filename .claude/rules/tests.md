---
description: Test code standards for [PROJECT_NAME] - applies to test files and test modules
paths: ["**/*.test.*", "**/*_test.*", "**/test_*.*", "**/tests/**", "**/__tests__/**"]
---
# Test Discipline

Rules for writing and running tests. Customize the globs above and the location convention below for [PRIMARY_LANGUAGE].

## Where tests live (CRITICAL)

Every language has its convention. **Pick ONE per repo and stick to it**, then document it here. Examples:

- Python: `tests/` or `test_*.py` siblings
- JavaScript / TypeScript: `__tests__/`, `test/`, or `*.test.ts` siblings
- Rust: `tests/` + inline `#[cfg(test)]`
- Go: `_test.go` siblings
- Java: `src/test/java/`

Keep test code **out of the shipping/production module** where the toolchain supports a separate test target. Test-only helpers, fixtures, and harness base classes belong in the test tree, never mixed into production source (mixing them can break optimized/release builds and bloats the shipped artifact).

## Naming

- Test files mirror the file under test: `foo.ts` -> `foo.test.ts`.
- Test names describe **what** is being tested, not **how**:
  - GOOD: `it("returns empty array when input is null")`
  - BAD: `it("test null input")`
- Group related assertions with `describe` (or your framework's equivalent). Namespace categories consistently (e.g. `[Module].[Feature].*`).

## Structure: AAA

Each test has three acts:

1. **Arrange** - set up state.
2. **Act** - invoke the thing under test.
3. **Assert** - verify the outcome.

One assertion per test is ideal but not dogma. Multiple assertions for a single Act are fine when they check different facets of the same outcome. Clean up in an `after`/`teardown` hook to prevent flaky, order-dependent tests.

## What to test

- **Happy path.** The function does what it says when given valid input.
- **Failure paths.** Invalid input, dependency failure.
- **Edge cases.** Empty input, boundary values, null/undefined, duplicates.
- **Regression tests.** When you fix a bug, add a test that would have caught it.

## What not to test

- Internal implementation details that change as you refactor. Test behaviour, not structure.
- Framework/library code. Trust your dependencies.
- Trivial getters and setters.

## Flaky tests

A test that fails intermittently is worse than no test. When you find one:

1. Reproduce it (run the suite several times).
2. Quarantine it (skip or mark flaky) so it does not block CI.
3. Fix the root cause (usually timing, shared state, or ordering).
4. Re-enable when reliable.

Never `sleep()` to fix a flaky test. That treats the symptom.

## Fixtures & secrets

- **Never commit real credentials.** Use placeholder values or environment variables.
- **Clean up after yourself.** Tests that create files, DB rows, or subprocesses must remove them in a teardown hook.
- **Isolated state.** Each test should be runnable in any order.

## Running tests

```
[TEST_COMMAND]
```

See `.claude/rules/build.md` for the exact invocation and any flags for coverage, parallelism, or running a specific test. Run the suite as a milestone check, not after every edit; a clean build usually suffices for quick iteration.

## Coverage

Track coverage but don't worship the number. 80% of useful tests beats 100% of contrived ones.
