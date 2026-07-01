# Iteration Loops (the bounded-loop discipline)

The methodology for running ONE bounded improvement loop well. Not a tool, a habit. This names it
so it stays consistent across the project.

## Two different things, do not confuse them

- **Native `/loop`** (built in) = the SCHEDULING / repetition axis. "Run this prompt or slash
  command on an interval, or self-paced." Use it for `/loop 5m /sup-test`, "keep checking the deploy",
  "poll until X".
- **This doc** = the METHODOLOGY axis: how to run ONE bounded improvement loop well.

## A loop declares four things, up front

1. **Goal** — the concrete end state ("dead links = 0", "build is green", "the page renders correctly").
2. **Success metric** — how you OBJECTIVELY know (a linter count, exit code, a diff against expected,
   a test pass). Prefer a number or a gate, not a vibe.
3. **Action on result** — what each pass does with the measurement (fix the top finding, re-run the
   failing case, narrow the repro).
4. **Stop condition** — success, a blocker (needs the owner / a decision / an unavailable resource),
   or a plateau (K passes with no metric improvement). Bounded: never loop unbounded.

Run bounded passes; apply the metric AFTER each pass; halt on one of the three stop conditions.

## End every loop with a one-line receipt

`goal -> metric before/after -> passes -> outcome (done | blocked:<why> | plateau) -> residual`.
Example: `dead links -> 45 to 0 over 2 passes -> done -> 84 ambiguous left (low-priority)`.
The receipt is what makes a loop auditable instead of "I poked at it for a while".

## Where this pattern already lives

- `/sup-diagnose`: investigate -> fix-plan -> subagent review, until the plan survives review.
- `/sup-build`: compile -> read errors -> fix, until green.
- lint / health checks: the linter count is the metric; fix the top category; re-lint; stop at clean.

When you start an iterative task, state the four things in one line first. That is the whole
discipline: structure the loop, leave a receipt, do not install anything.
