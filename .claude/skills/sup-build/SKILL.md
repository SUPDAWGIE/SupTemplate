---
name: sup-build
description: "Use when the user wants to run the project build and see results, e.g. \"build it\", \"does it compile\", \"build and fix errors\". Reports build errors and fixes simple ones when asked."
argument-hint: "[optional: target, configuration or flags]"
allowed-tools: Read, Edit, Grep, Glob, Bash, mcp__ide__getDiagnostics
---

When invoked as `/sup-build [args]`:

## Phase 1: Find the build command and the target

The command is `[BUILD_COMMAND]`; read `.claude/rules/build.md` for the project's actual value,
its targets and configurations. If it is unset or still a placeholder, ask the user.

Pick the target and configuration **the changed code actually runs in**. A fast error-check
configuration is fine while iterating, but the build that verifies a change matches the binary that
will execute it; when a changed contract is consumed by several targets (app + tests, client +
server), build each one. Say which configuration you built in the report.

When `mcp__ide__getDiagnostics` is available, check current IDE errors first; they often name the
failure before a full build does.

## Phase 2: Run

Run from the checkout root:

```bash
[BUILD_COMMAND] [args]
```

Capture stdout, stderr, and the exit code.

- Machine-specific toolchain locations come from the environment variables or ignored local config
  the build rule names; never hardcode or commit a per-machine path to make a build pass.
- A build that replaces binaries a running process is using (a dev server, a long-lived tool, an
  app other sessions share) needs that process stopped or coordinated first, per the project's rule.
  Prefer a configuration that does not collide with the running one for plain error checks.

## Phase 3: Parse output

### Success

```
[PROJECT_NAME] build: OK  (<configuration>, <duration>, <N> warnings)
```

One line.

### Failure

Extract the FIRST error and classify:

| Signal | Category | Next step |
|---|---|---|
| Parser / type / syntax error | Source code | Read and fix |
| "Module not found" / "cannot resolve" | Dependency | Check lockfile / module dependency list, suggest install command |
| "Undefined reference" / "undefined symbol" / "unresolved external" | Linker | Check linker inputs and module dependencies |
| "Incomplete type" / forward-declared type used by value | Header / include | Include the full definition where the type is a member |
| "Permission denied" / "file not found" / "env var X unset" | Config / env | Check `.env`, permissions, the documented env vars |
| "Requires version X, found Y" | Toolchain | Version-pin or upgrade |
| "Invalid character" / "missing type specifier" on line 1 of a known-good file | Encoding (BOM / line ending) | Check for a UTF-8 BOM (`EF BB BF`) on line 1 |
| Test-only symbol not found in a shipping configuration | Module boundary | Move test code to the test module (`.claude/rules/tests.md`) |
| File locked / cannot overwrite output | Running process | Stop or coordinate the process holding the binary |

Report:

```
[PROJECT_NAME] build: FAILED (<configuration>)

First error: <file:line>
  <error message, trimmed to 2-3 lines>

Category: <category from table>
Suggested fix: <concrete next step>
```

## Phase 4: Fix and follow up

- If the user asked to build-and-fix, or the build is part of already-authorized work, fix a small,
  clear first-error cause directly and re-run the build; do not ask again per fix. Otherwise report
  the fix and offer it.
- If the error pattern is a known project gotcha, link to the relevant `.claude/rules/` entry or the
  project's debug notes.
- For complex build issues, delegate to the `build-debugger` agent with the first error location and
  full file context.

## Phase 5: Update the task record if milestone

If this build is a milestone (e.g. "build passes after big refactor"), add a 1-line checkpoint to the
task record (and to `production/session-state/active.md` only when it belongs to this task).

## Background Mode

When the user wants to continue working while the build runs:
1. Run the build command with `run_in_background: true` on the Bash tool
2. Immediately respond: "Build running in background. Continue working — I'll report when it finishes."
3. When the background task completes, check the output
4. If errors: report them grouped by file and fix the simple ones inline; dispatch `build-debugger` for complex issues
5. If success: brief one-line confirmation

**Use background mode by default** for long builds (full / release / packaging configurations); use
the foreground for a fast incremental build unless the user wants to keep working.

---

## Rules

- **Build what runs.** Verifying in a configuration the code never executes in proves nothing about the change
- **Extract the first error.** Everything after the first error is usually a cascade. Ignore it
- **Don't paste full logs.** Summarize. Show the error. Offer or apply the fix
- **Classify before diagnosing.** A dependency error and a syntax error have completely different fix paths
- **Verify fixes by re-running.** Don't declare "fixed" from a diff alone
- **Don't silently ignore warnings.** Surface them with a count even if the build succeeds
- **Never weaken the build to pass.** No disabling warnings-as-errors, skipping a target or removing a check to get green
