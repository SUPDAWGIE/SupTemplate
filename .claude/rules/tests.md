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

## Naming and structure

- Test files mirror the file under test: `foo.ts` -> `foo.test.ts`.
- Test names describe **what** is tested, not **how**: `returns empty array when input is null`, not `test null input`.
- Namespace categories consistently (e.g. `[Module].[Feature].*`). Where the runner selects by prefix, keep categories **siblings, never nested**: a category that is a strict prefix of another cannot be selected alone.
- Arrange, Act, Assert. Several assertions on one Act are fine when they check facets of the same outcome. Clean up in teardown so tests run in any order.

## What to test

- **Happy path**, **failure paths** (invalid input, dependency failure), **edge cases** (empty, boundary, null, duplicates).
- **Behaviour, not structure.** Do not test implementation details that change with refactors, framework/library code, or trivial accessors.
- **Drive a component at production cadence.** Ask who calls it in the real system and how often, and make the test match. Once-only setup cannot see a defect that only the repeat causes, and pure unit tests never see who calls them.

## Regressions and red-then-green

- For a reproducible logic defect, **pin a regression test RED before the fix** when practical, then show it green. A script, config or content defect may need another decisive reproduction instead.
- **Never weaken an assertion, widen a tolerance or skip a case to make a run pass.** A failing check is evidence; fix the code or record an explicit, owner-visible deferral.
- A red-then-green control asserts the **quantity** it moved, not only that it flipped: a partial mutation (one branch of three disabled) produces an honest green on less coverage, and only a printed count tells them apart.
- When a fix makes the defect **unreachable** (the bad case can no longer be constructed), its old red test may stop being able to fire. That is the right signal; confirm it before restoring the test.

## Anti-vacuity: a test must be able to fail on the real input

- **A driver names its red control.** Every script that drives the running product (UI automation, an
  end-to-end scenario, a smoke run) says how it FAILS when the effect it checks is absent, and that case
  has been run once. A check that reads the tool's own return instead of a measured effect passes over
  the defect it exists for. It also exits non-zero when the environment is not the one it expects.
- **One negative fixture per rule**, violating that rule and nothing else. A fixture that breaks N rules only tests their OR. Table-drive the fixtures and name the rule in each failure. Sweep every rule by disabling it in turn; do not sample two and infer the rest. A rule no input can reach alone gets an honest note, not a synthetic fixture bought to silence the sweep.
- **Test the acquisition half.** The parsing, I/O and missing-input branches of a gate are where it meets reality and where synthetic fixtures never go. Give them their own red case, and make "cannot tell" a distinct verdict from "fine": a gate that fails open on missing input reports success while reading nothing.
- **A fake states how it differs from reality along the axis the test exercises.** A fake that is SIMPLER on that axis (closes a handle the real thing holds open, settles instantly where reality takes time) or MORE CAPABLE (manufactures state the shipped path fails to reach) is a green light on a lie. Per fixture line ask: does the shipped path do this, or am I doing it for it?
- **Name the comparator.** Assertions about case, whitespace or exact form spell the comparison mode explicitly (many helpers are case-insensitive by default); computed float equality names its tolerance.
- **Derive a gate's bar** from an independent enumeration of its subjects, not a literal snapshot.
- **Shared state gets more than one holder, in more than one order.** A single-holder test of a shared resource never exercises the contention the resource exists to arbitrate.
- **A gate's name and verdict text promise only what it can actually fail on.** Every precondition a verdict message states is a clause the gate owes a check for, and a printed remedy names only a destination the tool has verified.

## The two tiers

- **Fast tier:** pure-logic tests only (no network, database, external service, real filesystem state or full application runtime), so they run in seconds against the code just built. Run it when shared logic or invariants may be affected, and rerun the affected tests after repairs.
- **Full tier:** integration and end-to-end tests that need the real runtime. Run it for relevant integration or runtime risk, at milestones, or on explicit request.
- **Cadence is change-driven.** A phase boundary or task close alone does not require another run, and a green suite is not repeated because a chat ended. Visual-only work needs rendered evidence, not a logic suite.
- If tier membership is an explicit list, **register each new pure test in it**: a test left off the list silently never runs in the fast loop.

## Running tests

```
[TEST_COMMAND]
```

See `.claude/rules/build.md` for the exact invocation and flags (coverage, parallelism, single test).

- **"Matched nothing" is not a pass.** A filter that selects zero tests, or a runner that reports `Ran 0 tests ... OK`, proves nothing, and a red produced by a no-match filter is not a demonstrated red. Make runners print the selected count before the verdict, and check it.
- **Run a new test alone before trusting it in the tier.** A test that crashes the process does not fail red; it silences every test that would have run after it while the run still looks complete. Guard any index a failed read could push out of range, so a crash becomes a red.
- **Capture the whole log** to a file and grep the summary lines; do not judge a run through `tail` of interleaved stdout/stderr.
- A red in a test file you did not write may be another session's work in a shared checkout: check `git status` and the file's recent log before fixing it.

## Known reds

Known reds are quarantined, never re-explained. Keep ONE list that every runner reads: test, reason,
owner, expiry date. A failing test with a current row prints as quarantined and does not set the exit
code; an expired row or any other failure stays red. The commit that fixes the test removes its row. A
red that is not on the list is a new red, not "pre-existing".

## Test hooks stay out of production paths

A fixture or test reaches production state through an interface seam, never through a branch inside a
production getter. If the code already has such branches, freeze their count in a baseline that may
shrink and never grow.

## Flaky tests

A test that fails intermittently is worse than no test. Reproduce it (run several times), quarantine it so it does not block CI, fix the root cause (usually timing, shared state or ordering), then re-enable it. Never `sleep()` to fix a flake; poll with a bounded deadline instead.

## Fixtures and secrets

- **Never commit real credentials.** Use placeholder values or environment variables.
- **Clean up after yourself.** Tests that create files, rows or subprocesses remove them in teardown, and never test contention by overwriting live work: use isolated fixtures.

## Coverage

Track coverage but don't worship the number. 80% of useful tests beats 100% of contrived ones; a test count is not an acceptance metric.
