---
name: sup-code-review
description: "Use when the user wants changed/staged code, a specific file or a PR reviewed for correctness, design conformance, safety and performance, e.g. \"review this\", \"review before I merge\". Produces a severity-ranked review with a verdict. For a commit message use /sup-commit."
argument-hint: "[optional: specific file, path glob, or PR to review]"
allowed-tools: Read, Grep, Glob, Bash, mcp__ide__getDiagnostics
---

When invoked as `/sup-code-review [optional file/scope]`:

## Phase 1: Scope

Determine what to review:

- A specific file/glob/PR was provided → review that
- A revision range or a request for the whole working tree → honor it
- No arg → the current task's own files, from the task record, the author's list or this session's edits;
  in a shared checkout the working tree also holds other sessions' work, so do not review everything dirty
- No task files known → staged changes, else the working tree, and say which

```bash
git --literal-pathspecs status --short --untracked-files=all -- <files...>
git --literal-pathspecs diff HEAD -- <files...>
```

Include new files, deletions and both sides of renames. `git diff` does not show untracked files, and a
new file can be the only implementation of a required behavior: read it on disk. Never stage files to
reveal their diff. If staged and unstaged edits differ, inspect both. If the scope cannot be recovered,
state the gap or ask one focused question. If nothing to review, report and exit.

## Phase 2: Read files + existing diagnostics

Read each file in full. Don't review from the diff alone; you need surrounding context. For large
changes (>10 files), group by directory and review one group at a time.

Use `mcp__ide__getDiagnostics` when it is available to collect compiler/linter errors and warnings.
If it is unavailable, use the existing build/test evidence and state that limit. Do not rerun a
passing suite merely to enter review.

## Phase 3: Stage 1 — trace every design behavior to code

Do this BEFORE the checklists below. If the change has a `docs/tasks/<name>/design.md` (or the task
folder's README / fix plan), read it first. **Every behavioral sentence in it is a CLAIM about code
that now exists.** A design doc is written before the code, which is right; nothing re-reads it after,
which is the gap. Writing-before is a design practice; re-reading-after is a verification practice.

For each behavior relevant to the changed scope (all required behaviors at final acceptance), return
one of three outcomes:

- **traced**: the `file:line` that implements it, plus the regression test, targeted check or
  explicit owner-only verification that pins it. Record a pending check as unverified.
- **false**: the code does something else. Quote the doc sentence AND the `file:line` that
  contradicts it. This is a finding, and **the doc is part of the fix**.
- **never reached the diff**: the behavior is unimplemented. Also a finding.

Watch for intent written in the grammar of behavior ("the handler is kept alive for as long as its
document is open"): such sentences read as facts and are the ones most often false.

**This stage traces the diff against the DESIGN, deliberately: the design is the contract the
implementer was given.** It is therefore blind to a requirement lost on the way INTO the design (check
the design against itself and it agrees). That hole is closed once per task by the blind acceptance at
delivery (`.claude/docs/development-workflow.md` §8), which reads the owner's original brief and is
denied the design. Do not run it here and do not consider it covered by this stage.

## Phase 4: Apply the checks

Review each file against these **language-agnostic categories**, applying only the ones a file
touches. **Customize these checks for `[PRIMARY_LANGUAGE]` in this skill**: add the idioms, footguns
and framework rules that matter for your stack (memory model, concurrency primitives, error-handling
convention, packaging/shipping constraints, project invariants from `.claude/critical-rules.txt`), and
delete categories that don't apply.

### Correctness
- Does the code do what its docstring/comment says?
- Edge cases: empty, null, zero, negative, overflow, boundary, concurrent
- Off-by-one / fencepost bugs
- Logic that duplicated another path and could drift
- Reused callables called with their real signature and return shape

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

### Shipping & build configurations
- Test-only code and dependencies stay out of shipped modules
- Nothing relies on a debug-only or desktop-only API in a configuration that lacks it
- Encoding / line-ending issues (e.g. a UTF-8 BOM on line 1) in files the toolchain is strict about

### Persisted data & contracts
- A schema / file-format / persisted-data change carries a version bump, compatibility and migration
- Public signatures or config keys changed without updating their consumers

### Naming & conventions
- Names accurately describe purpose; follow the project convention (prefixes, casing)
- No dead code, no commented-out blocks
- Comments explain *why*, not *what*; no tracking codes (phase / ticket IDs) in comments or log text
- Logging uses the project's category/format (`[LOG_CATEGORY_PREFIX]`)

### Performance
- Hot paths: loops, high-frequency callbacks — allocations moved out?
- N+1 / repeated work that could be batched or cached (with correct invalidation)
- Unnecessary async / sync overhead
- Data-structure fit for the access pattern; scales to the stated load

### Test coverage
- Checks for the change? Happy path AND failure paths?
- Any new public API without a test?

## Phase 5: Report

Lead with the actionable findings, ordered by severity. Each one cites the location, the observable
failure, the evidence and the remedy:

```
1. [Critical] path/to/file.ext:123 — <what goes wrong, for which input> — <fix>
```

Then the design-behavior trace (only the false and never-reached rows, plus anything unverified), and the
residual risk. When there are no findings, say so. Skip empty headings and lists of routine passes. Omit
the trace when no design or plan exists, and say so in one line.

End with `### Verdict: APPROVE`, `### Verdict: APPROVE WITH CHANGES` or `### Verdict: RETHINK`.

Severity:
- **Critical**: will cause a crash, a ship/build failure, data loss, or a security hole
- **Warning**: violates a project convention or may cause a bug
- **Suggestion**: optional improvement

**The verdict line is mandatory**: the delivery phase of the workflow consumes it, and a gate that
reads a value nobody emits is no gate. If the verdict is not APPROVE, the reviewer does not commit on
the author's behalf.

## Phase 6: Update the task record

If this review is a milestone, add one line to the task record (and to
`production/session-state/active.md` only when it belongs to this task):
- `[x] Reviewed <scope> — <verdict>, <N> critical issues`

---

## Rules

- **Cite file:line always.** "in the handler" is useless; `src/api/handlers.ext:42` is actionable
- **Every issue needs a fix.** "This is bad" without "do this instead" is grumbling, not review
- **Severity ordering is meaningful.** Critical blocks merge; Warning is pressure; Suggestion is polite
- **No hallucinated issues.** Only flag what the code shows. If uncertain, phrase as "Verify: does X handle Y?"
- **Separate observation, interpretation and remedy.** Say what the code does, why it matters, then the fix
- **Reference rules, don't restate them.** `"Violates .claude/rules/<lang>.md"` beats re-explaining the rule
