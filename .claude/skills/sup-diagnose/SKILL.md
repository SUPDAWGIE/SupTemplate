---
name: sup-diagnose
description: "Use when the user wants an existing bug or suspicious behavior investigated and a reviewed fix-plan written, e.g. \"check our X logic, figure out why Y happens, write up a fix plan and review it.\" Plan-only by default; lands the fix only when the user explicitly asks. For a brand-new greenfield feature use /sup-design-feature; to improve/rework an existing feature use /sup-improve."
argument-hint: "<system or behavior to investigate>"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent
---

When invoked as `/sup-diagnose <description>`:

This is the standard "investigate -> diagnose -> design fix -> review -> update doc"
loop. The default deliverable is a reviewed design doc with an implementation plan; **do
NOT implement the fix** unless the user explicitly asks. When they do ask to land it, run the
**land-it `fix` front-half** (below) instead of stopping at the plan. This is the off-spine `fix`
phase of the pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md).

Guiding principle: **never delegate understanding.** Read the core source yourself
and form the diagnosis yourself. Subagents are for breadth (locating code) and for
*reviewing* your plan, not for producing the root cause. Confirm hypotheses against
REAL data, not just source reading.

## Phase 1: Investigate (gather evidence from every source)

Work the evidence in roughly this order, stopping early once the cause is conclusive:

1. **Source.** Locate and READ the relevant classes/modules yourself (Glob/Grep -> Read).
   Read both the authoring/config path AND the runtime path when they exist separately. Trace the
   data all the way to where it is consumed so you don't stop at the wrong layer.
2. **Docs.** Read the project context anchor, the relevant domain index / system page. Existing
   design/feature docs often already explain intended behavior. Check `.claude/rules/*.md` for the
   gotchas governing this code.
3. **Live state (the step that catches what source-reading can't).** Inspect the ACTUAL
   configuration / deployed values / data fixtures, not the defaults you assume from the source:
   - Dump the real per-instance values (config files, environment, database rows, fixtures) to a
     scratch file and Read it.
   - Real config values routinely flip the diagnosis (a stale flag, a non-default setting, a shared
     seed, a units mismatch). Get them before theorizing.
4. **Logs.** Check existing logs for the relevant lines before adding new ones.
5. **Git.** `git log --oneline -15` and `git diff --stat` if a regression — find when the behavior
   changed.

## Phase 2: Diagnose (and add logs ONLY if still uncertain)

- State the root cause(s) precisely, ranked by contribution, each cited as
  `file:line`. Identify the *core defect* (often: duplicated logic that drifted, a
  units/coordinate mismatch, an order-dependence, a lifecycle bug).
- **Do NOT add diagnostic logs or burn a build cycle if source + live-data already
  prove the cause.** Logging is for the USER to *confirm the fix later*, not to prove
  what's already proven.
- If the cause is genuinely runtime-dependent and unproven, add a targeted log line, tell the user
  exactly what to capture, and pause for the recapture.

## Phase 3: Write the design doc

Create the fix-plan doc inside the owning TASK folder (`docs/` is task-first). Resolve the slug
(explicit arg > `production/session-state/active.md` current task > git branch > ask):

- Write `docs/tasks/<slug>/fix-plan-<YYYY-MM-DD>.md`. If the bug belongs to an existing task
  (a feature with a `design.md`, or any other `docs/tasks/<slug>/` folder), drop it in that
  folder; otherwise create a new `docs/tasks/<slug>/` folder with a 1-3 line `README.md`.

(`status: design`, full frontmatter per your project's docs rule.) A fix plan is a WORKING doc, so it
lives in the committed `docs/` tree, NOT in the durable knowledge base. For a pure postmortem of an
already-fixed bug, an `incident`/postmortem doc is the durable home instead (a postmortem is durable
knowledge; a forward fix-plan is not).

Write incrementally (skeleton headers first, fill section by section) per
[`.claude/docs/context-management.md`](../../docs/context-management.md). Sections:

- **Problem statement** — symptom, exact repro, and the CONFIRMED config from Phase 1
  (a table of the real values, not assumptions).
- **How it works today** — the pipeline(s), as a table when there are parallel paths.
- **Root cause analysis** — ranked `RCn`, each with `file:line` and severity.
- **The core defect** — the one-sentence "why this keeps happening."
- **Proposed fix** — concrete, with signatures, the canonical design decisions, and
  WHY each. Prefer deleting duplication over patching each copy.
- **Design decisions** — call out the genuine forks (and your pick + rationale).
- **Implementation plan** — numbered steps with `file:line`, split into commits if a
  behavior change rides along.
- **Verification plan** — how the user confirms the fix (the temporary log goes here),
  plus acceptance criteria including a regression guard (the control case).
- **Alternatives considered** — including the lower-risk fallback.
- **Open questions for reviewer.**

## Phase 4: Targeted subagent review (find flaws, don't rubber-stamp)

Pick reviewers by domain rather than always running the full panel. **`software-architect` is
mandatory** (the user wants "a clean architecturally correct fix"). Add the relevant specialist(s)
your project defines (a test/QA specialist, plus any domain specialist for the affected system).

Launch them **in one message** (parallel). For a large / multi-subsystem design,
delegate the whole review to `/sup-design-review <path>` instead.

Each prompt MUST be self-contained (the agent has none of this conversation):
- Point at the doc path + the specific source files (absolute paths).
- State the confirmed root cause and the proposed fix in 3-5 lines.
- List the specific things to validate (operator order, coordinate/units space, lifecycle,
  thread-safety, double-apply, order-dependence — whatever the fix hinges on).
- "This is a REVIEW task — do NOT write code. Find flaws in the PLAN before
  implementation. Return a verdict + prioritized concrete issues + your call on the
  open decisions. Signal over length."

## Phase 5: Fold the review back in

- Update the doc to a final, internally-consistent plan incorporating every
  actionable finding (resolve the open questions).
- Append a **Review log (YYYY-MM-DD)** section with each reviewer's verdict and the
  one-line summary of what changed because of them.
- Report to the user: the root cause in 2-3 lines, the doc link, the review verdicts,
  and that the plan is ready to implement on their go-ahead. Update
  `production/session-state/active.md`.

## Phase 6 (OPTIONAL): land the fix (the `fix` front-half)

Run this ONLY when the user asks to land it (not by default). It is spec-first, no depth dial (a bug
has one correct cause). Order:

1. **Localize.** You already read the core source in Phase 1; if the blast radius is unclear, dispatch a `build-debugger` or `Explore` agent to pin the exact `file:line` set the change touches. Understanding stays yours (Phase 1-2); the agent is for breadth only.
2. **Triage against the design.** Classify the bug vs `docs/tasks/<name>/design.md` + prior postmortems: **regression** (worked before, a commit broke it), **design-bug** (the design itself was wrong), or **gap** (a behavior the design never covered). A gap-fix appends a `<!-- added-by-fix: <date> -->` behavior line to the design so the spec stops being silently incomplete.
3. **RED pinning test.** Write the minimal failing test in the project's test location. Quote the failing line before any production code, and classify it GOOD-red (fails for the right reason). **A bug that cannot be pinned by a RED test STOPS the skill** — say so and return to the plan; an unpinnable fix can silently not-fix.
4. **Minimal GREEN.** The smallest change that makes the RED test pass. Prefer deleting duplication over patching each copy. Don't weaken the test to pass.
5. **Gate.** Build clean; run `/sup-test` for the affected category at this milestone.
6. **Fix record.** Write `docs/tasks/<slug>/_fixes/<date>-<short>.md`: symptom, confirmed root cause, the RED test name, the fix, the triage class. **Recurrence check:** grep BOTH `_fixes/` AND the postmortem store for the same signature — the two-places-or-it-returns rule (a recurring bug whose record exists in neither place will be re-diagnosed from scratch).
7. **Recommend `/sup-code-review`** if the fix touched >5 files or crossed a module.

The `<!-- added-by-fix -->` markers and `_fixes/` records fold into the relevant postmortem on ship,
same as any durable knowledge.

## Rules

- **Understanding is yours, review is theirs.** Don't ask a subagent to produce the
  diagnosis; ask it to break your plan.
- **Confirm with real data.** Inspect the actual configs/values before trusting source defaults.
  This is the step that most often changes the answer.
- **Don't burn build cycles to prove the proven.** Logs are for the user's post-fix
  confirmation when the cause is already certain.
- **Prefer dedup over symptom-patching.** If logic is duplicated across paths, the fix
  is one shared function both call, not parallel edits.
- **Stop at the plan.** Implementation is a separate, explicitly-requested step.
- Clean up scratch files or leave them noted; never commit them.
