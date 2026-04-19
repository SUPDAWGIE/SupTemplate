---
name: test
description: "Run the project's test suite per .claude/rules/build.md. Shows results, highlights failures."
argument-hint: "[optional: test filter or path]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/test [filter]`:

## Phase 1: Find the test command

Read `.claude/rules/build.md` for the project's test command (the `[TEST_COMMAND]` placeholder).

If unset or still a placeholder, ask the user for the command.

## Phase 2: Run

```bash
<TEST_COMMAND> [filter]
```

- If the user passed a filter, append it (most test runners accept a filename/pattern)
- Capture stdout and stderr
- Record the exit code

## Phase 3: Parse output

Extract:
- Tests run / passed / failed / skipped
- Duration
- Failing test names + error locations
- Coverage numbers (if reported)

Don't paste the whole log. Summarize.

## Phase 4: Report

### Pass case

```
[PROJECT_NAME] tests: <N> passed, <M> skipped in <duration>
```

One line.

### Fail case

```
[PROJECT_NAME] tests: <X> failed of <N>

Failures:
  1. <test name>  (<file:line>)
     <one-line error>
  2. …

Run `<TEST_COMMAND> <filter>` to isolate.
```

## Phase 5: On failure — offer follow-up

If tests fail:
- If a single test fails with a clear cause, suggest the fix
- If multiple tests fail, group by file and suggest running one file's tests to isolate
- If the failure looks like a build/config issue (not an assertion), delegate to `build-debugger` agent
- If the test is flaky (passed before, fails now, no code change): suggest running it 10 times to confirm flake

Don't auto-fix without confirmation.

## Phase 6: Update session state

If the test run is a milestone (e.g. "tests pass for feature X"):
- Update `production/session-state/active.md` with a 1-line checkpoint

---

## Rules

- **Don't swallow output silently.** If the command returns non-zero, report it
- **Don't paste entire logs.** Summarize. Extract. Show the failing bit
- **Respect test runner output.** If Jest groups by file, group by file. If pytest uses short traces, use them
- **Don't re-interpret test names.** If the test is named "test_null_handling_boundary_case", don't rewrite it to "null handling test"
- **Flaky ≠ broken.** Call out flake patterns explicitly; they need a different fix path
