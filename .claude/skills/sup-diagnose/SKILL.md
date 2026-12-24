---
name: sup-diagnose
description: "Use when the user wants an existing bug or suspicious behavior investigated and a fix plan written, e.g. \"figure out why Y happens and write up a fix plan\", or asks to land a fix. Plan-only unless the user asks to land it. For greenfield features use /sup-design-feature; to rework an existing feature use /sup-improve."
argument-hint: "<system or behavior to investigate>"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent
---

# Investigate a defect

Honor the request. Explain a symptom when asked why, deliver a reviewed plan for a plan request, and
carry an authorized fix through verification. An investigation alone does not authorize source, data or
settings changes. Treat a suggested cause as a testable hypothesis, including one the owner proposed.

Never delegate understanding: read the core source and form the diagnosis yourself. Agents are for
breadth (locating code) and for trying to break your plan. If the `run-dashboard` extra is installed,
start a run with `--flow diagnose` for multi-step work; a question answered in one reply needs none.

## Establish the evidence

Identify the expected behavior, the observed failure, the affected configuration and a result that would
refute the leading explanation. Use the least disruptive check that separates the plausible causes. Stop
collecting information when it no longer changes the decision.

- **Trace the real path** from input or authoring to the runtime consumer, so you do not stop at the wrong
  layer. Search the source, the logs, prior fixes and the system's design docs. For a regression compare
  the affected paths with a known-good revision, and inspect this task's uncommitted changes.
- **Read the live state, not the defaults.** Actual configuration, deployed values, database rows and
  fixtures routinely flip a diagnosis (a stale flag, a units mismatch, a shared seed). Dump nested or
  numerous values to a scratch file and read it. Prefer saved evidence when it matches current inputs.
- **Use runtime evidence when it matters**: a replay, a focused test, a measured capture. Verify the right
  build, environment and observation point. A signal present at one stage and absent at the next narrows
  the search to that interval.
- **Prove the setup before blaming the product.** Establish a known-good control under the same setup.
  Check that an injected fault took effect and that restoring the control brings the expected behavior
  back. A failed setup leaves the claim inconclusive.

When an approach fails, name what was missing and change the experiment. Add focused logging only when
source and live data cannot settle the cause and it is within scope, in a `[LOG_CATEGORY_PREFIX]`
category with no tracking codes in the message. Record any instrumentation you leave behind.

Ask the owner only for evidence that needs them: a physical device, a specific recording, a subjective
judgment. Give a short reproduction and the exact missing signal, and continue independent checks.

## Explain or plan

Show the symptom, the decisive observation, the mechanism and where the evidence is. Cite source by file
and symbol, and runtime evidence by run, log event or time. Mark each claim **measured**, **inherited** or
**inferred**; an unresolved cause is a hypothesis. Name the core defect in one sentence (often duplicated
logic that drifted, a units mismatch, an order dependence or a lifecycle bug).

For a requested or substantial fix plan write `docs/tasks/<slug>/fix-plan-<YYYY-MM-DD>.md` in the owning
task folder, with frontmatter per `docs/README.md`; a new non-feature task gets a short README. A concise
answer or an inline plan is enough for a small, settled case. A postmortem of an already-fixed bug is
durable knowledge and belongs in the wiki instead.

Cover the current behavior and the confirmed configuration, the competing causes and their evidence, the
proposed change with signatures, the real trade-offs, dependencies, regression checks (with a control
case) and the open owner decisions. Prefer removing the shared cause to patching each copy.

## Review the risk

Self-review routine fixes. High-risk ones (persisted data or schema compatibility, concurrency, lifecycle
or resource ownership, cross-module contracts) and explicit deep-review requests get an independent
reviewer matched to the unresolved risk from the [agent roster](../../agents/_index.md). Send a large
cross-system design through `/sup-design-review`.

Give a reviewer the evidence, the paths and a concrete way the proposal might fail. Ask it to break the
plan and return prioritized findings with a verdict, not to write code. Resolve the material findings and
record the decisions before proceeding within the approved scope.

## Land an authorized fix

A landing request, now or in the original ask, authorizes this section through its checks. It does not
authorize publishing.

1. **Triage.** Search both `_fixes/` folders and the wiki's postmortems for the same signature; a recurring
   bug whose record exists in neither place gets re-diagnosed from scratch. Classify it: a **regression**, a
   **design bug**, or a **gap** the design never covered. For a gap, add the missing behavior to the design
   with `<!-- added-by-fix: <date> -->`.
2. **Regression evidence.** Choose a check that fails on the defect and passes for the intended behavior,
   and state it before changing code. Prefer a focused failing test in the project's test location
   (`.claude/rules/tests.md`) and confirm it fails for the right reason. Configuration, content or visual
   defects may use a targeted reproduction. Record any verification limit.
3. **Smallest coherent repair.** Never weaken the test or check to make it pass.
4. **Gate.** Build the target the code runs in (`[BUILD_COMMAND]`) and run the affected tests
   (`[TEST_COMMAND]`). Compare the failing case and a neighboring control after the repair. Apply the review
   policy in `development-workflow.md` §7, and consider `/sup-code-review` for a change across modules or
   more than five files.
5. **Fix record.** Write `docs/tasks/<slug>/_fixes/<date>-<short>.md`: symptom, cause, class, repair and
   regression evidence. Commit only when authorized, through `/sup-commit` with its `Fix:` trailer. Fold
   durable lessons into the owning wiki page on ship.

Report the result and every runtime, visual or owner-only check that stays unverified. Clean up scratch
files or name them; never commit them.
