---
name: sup-test
description: "Use when the user wants to run the project's test suite and see a pass/fail summary with failure diagnostics, e.g. \"run the tests\", \"run /sup-test\", \"run the auth tests\". Also covers background runs for long suites."
argument-hint: "[optional: test filter or path]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-test [filter]`:

## Phase 1: Find the test command

The command is `[TEST_COMMAND]` — read `.claude/rules/build.md` for the project's actual value.

If unset or still a placeholder, ask the user for the command.

## Phase 2: Run

```bash
[TEST_COMMAND] [filter]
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

Run `[TEST_COMMAND] <filter>` to isolate.
```

## Phase 5: On failure — offer follow-up

If tests fail:
- If a single test fails with a clear cause, suggest the fix
- If multiple tests fail, group by file and suggest running one file's tests to isolate
- If the failure looks like a build/config issue (not an assertion), delegate to the `build-debugger` agent
- If the test is flaky (passed before, fails now, no code change): suggest running it 10 times to confirm flake

Don't auto-fix without confirmation.

## Phase 6: Update session state

If the test run is a milestone (e.g. "tests pass for feature X"):
- Update `production/session-state/active.md` with a 1-line checkpoint

## Background Mode

When the user wants to continue working while tests run:
1. Run the test command with `run_in_background: true` on the Bash tool
2. Respond: "Tests running in background. Continue working — I'll report when they finish."
3. When the background task completes, parse results and report the pass/fail summary
4. If failures: show full failure details with file:line locations

**Use background mode by default** for long or rendering-dependent suites; use foreground for a fast
unit run unless the user asks to continue working.

---

## Rules

- **Don't swallow output silently.** If the command returns non-zero, report it
- **Don't paste entire logs.** Summarize. Extract. Show the failing bit
- **Respect test runner output.** If the runner groups by file, group by file; if it uses short traces, use them
- **Don't re-interpret test names.** If the test is named "test_null_handling_boundary_case", don't rewrite it to "null handling test"
- **Flaky ≠ broken.** Call out flake patterns explicitly; they need a different fix path
- **Run tests sparingly.** A full suite is expensive; use it as a milestone check, not a per-edit reflex — a clean build usually suffices for most iterations
