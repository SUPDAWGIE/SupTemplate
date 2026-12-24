---
name: sup-test
description: "Use when the user wants the project's tests run with a pass/fail summary and failure diagnostics, e.g. \"run the tests\", \"run /sup-test\", \"run the auth tests\". Also covers background runs for long suites."
argument-hint: "[optional: test filter, category or path]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-test [filter]`:

## Phase 1: Find the test command and pick the scope

The command is `[TEST_COMMAND]`; read `.claude/rules/tests.md` and `.claude/rules/build.md` for the
project's actual value, its tiers (e.g. a fast pure-logic tier vs a full integration tier) and its
filter syntax. If it is unset or still a placeholder, ask the user for the command.

Pick the scope that can observe the change:
- A filter or category the user named → run exactly that.
- Otherwise, the tests the change can affect, plus the fast tier when shared logic or invariants may
  be affected. The full integration tier is for integration/runtime risk, not a per-edit reflex.
- If the runner supports discovery (`--list`) or a dry run, use it to confirm the filter actually
  selects tests before a long run.

**Binaries must match the source under test.** A run against binaries built before the change does
not verify the new source; rebuild the relevant target first (`/sup-build`).

## Phase 2: Run

```bash
[TEST_COMMAND] [filter]
```

- Append the filter in the runner's own syntax
- Capture stdout and stderr, and record the exit code
- If the runner writes a per-run output directory or result file, note its exact path

Before a regression experiment, identify a passing control and the expected failure signal, and confirm
the fixture reaches the behavior. A broken setup, a missing test or a failed control leaves the behavior
inconclusive: fix the experiment before changing production code.

When pinning a regression test that is EXPECTED to fail (a RED test before a fix), say so before the
run, so the failure is read as the intended evidence rather than a regression.

## Phase 3: Parse output

Read THIS run's output and result file, never another run's log. Extract:
- Tests selected / run / passed / failed / skipped
- Duration
- Failing test names + error locations
- Coverage numbers (if reported)

**A pass needs positive evidence.** A zero exit code with zero selected or zero completed tests, or a
log that never reached the runner's completion marker, is NOT a pass: report it as "no tests ran" or
"incomplete evidence". Distinguish infrastructure failures (runner crashed, timeout, stale build, no
matches) from test failures; they need different fixes.

Separate quarantined failures (`.claude/rules/tests.md`, "Known reds") from new ones. Don't paste the
whole log. Summarize.

## Phase 4: Report

### Pass case

```
[PROJECT_NAME] tests: <N> passed, <M> skipped in <duration>  (<scope>)
```

One line.

### Fail case

```
[PROJECT_NAME] tests: <X> failed of <N>  (<scope>)

Failures:
  1. <test name>  (<file:line>)
     Expected: <X>   Actual: <Y>
  2. …

Log: <path to this run's log>
Run `[TEST_COMMAND] <filter>` to isolate.
```

### Infrastructure failure

```
[PROJECT_NAME] tests: NO RESULT  (<scope>)
Cause: <runner crash / timeout / no tests matched / stale binaries>
Next step: <rebuild / fix the filter / rerun with a larger budget>
```

## Phase 5: On failure — follow up

- If a single test fails with a clear cause, suggest the fix (apply it directly when fixing was part of
  the authorized work; never weaken the assertion to make it pass)
- If multiple tests fail, group by file and suggest running one file's tests to isolate
- If the failure looks like a build/config issue (not an assertion), delegate to the `build-debugger` agent
- If the test is flaky (passed before, fails now, no code change): rerun it several times to confirm
  the flake and report the pass/fail ratio

## Phase 6: Update the task record

If the test run is a milestone (e.g. "tests pass for feature X"), add a 1-line checkpoint to the task
record (and to `production/session-state/active.md` only when it belongs to this task).

## Background Mode

When the user wants to continue working while tests run:
1. Run the test command with `run_in_background: true` on the Bash tool
2. Respond: "Tests running in background. Continue working — I'll report when they finish."
3. When the background task completes, parse results and report the pass/fail summary
4. If failures: show full failure details with file:line locations

**Use background mode by default** for long or rendering/integration-dependent suites; use the
foreground for a fast unit run unless the user asks to continue working.

---

## Rules

- **Don't swallow output silently.** If the command returns non-zero, report it
- **No evidence, no pass.** Zero tests run is not green
- **Don't paste entire logs.** Summarize. Extract. Show the failing bit
- **Respect test runner output.** If the runner groups by file, group by file; if it uses short traces, use them
- **Don't re-interpret test names.** If the test is named "test_null_handling_boundary_case", don't rewrite it to "null handling test"
- **Flaky ≠ broken.** Call out flake patterns explicitly; they need a different fix path
- **Match the run to the change.** Rerun a suite only when a change, a failure or an unresolved risk invalidates the earlier result, not because a phase ended
