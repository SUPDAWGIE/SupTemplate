---
name: sup-improve
description: "Use when the user wants to \"improve / enhance / extend / rework / add to our X feature\" (an EXISTING system) and wants a reviewed improvement plan that preserves its contracts. For bugs use /sup-diagnose; for brand-new greenfield features use /sup-design-feature."
argument-hint: "<existing feature/system + the improvement goal> [--depth easy|medium|hard]"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent
---

When invoked as `/sup-improve <feature + goal>`:

Investigate the existing system, design the improvement and review its material risks. For a small,
low-risk change an inline plan is enough (expected behavior, existing constraints, real options,
verification); use the written design for substantial changes, a requested document or a changed
contract. A plan-only request or
semi mode stops for design approval. Full mode or prior implementation authorization persists:
proceed within that scope once the required decisions are resolved, without asking for the same
approval again.

Sibling skills (pick the right one): **`/sup-diagnose`** = something is broken (bug -> root cause ->
fix plan). **`/sup-design-feature`** = brand-new greenfield feature. **`/sup-design-review`** = the
independent deep review of an existing doc; this skill delegates to it for large reworks.
**`/sup-spec`** routes you if unsure. **`/sup-improve`** (this) = evolve an EXISTING system, grounded
in the existing implementation, with review and approval matched to risk and authorization.

This is the **rework lane** of the pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md); it shares the question
engine in `.claude/docs/` with `/sup-design-feature`: [`ask-style.md`](../../docs/ask-style.md),
[`socratic-loop.md`](../../docs/socratic-loop.md), [`interview-depth.md`](../../docs/interview-depth.md),
[`ambiguity-checks.md`](../../docs/ambiguity-checks.md). The one inversion vs greenfield: the relevant
implementation context (Phase 1) is required, so the interrogation is grounded in existing
constraints, not a blank slate.

**Dashboard (when the `run-dashboard` extra is installed):** unless the whole answer fits in one reply,
start a run with `--flow improve` and move its stages as the phases below begin and end
(`development-workflow.md` §5).

## Depth dial (optional `--depth easy|medium|hard`, default medium)

Per [`interview-depth.md`](../../docs/interview-depth.md): scales how much this skill ASKS vs DECIDES
and the Phase 4 review weight. Phases 1-3 completeness (the coverage floor + the always-on invariant
checklist) stays fixed at every level. Use the interactive question engine when requested; otherwise
ask only about unanswered material decisions.
- **easy** — decide reversible details and report them as assumptions; a batch veto is optional when requested.
- **medium** (default) — resolve the material decisions with the owner; select review by risk.
- **hard** — use `/sup-design-review` for an independent deep review, and explore alternatives and failure modes.

Independent review is required for high-risk changes (persisted state, concurrency, cross-system
contracts) or an explicit deep-review request; otherwise the author may review a bounded plan.
Interview depth does not set an agent count. Size (XS/S/M/L) is the orthogonal ceremony knob
(frontmatter on `design.md`): bigger = more sections + the contract/task-map stages, not more
paperwork.

Guiding principle: **understand before you change.** Read the existing implementation yourself,
learn WHY it's built the way it is, and write down what must keep working. The improvement extends
the system; it does not quietly break its current behavior.

## Phase 1: Investigate the existing system (understand what's there, and why)

Same evidence sources as `/sup-diagnose`, but the goal is comprehension + extension points, not a
root cause. Stop once you genuinely understand the current design.

1. **Source.** Locate and READ the current implementation yourself (Glob/Grep -> Read). Map the
   classes/modules, the data flow, the public surface, and the **extension points** the improvement
   will hook into. Note the existing behavior and contracts you must NOT break.
2. **Docs.** Read the feature's existing design doc and the relevant system pages; use an index or
   retrieval only when needed to locate them. The design doc often already has a roadmap or PARKED
   phases this improvement should fold into rather than duplicate. Check the `.claude/rules/*.md`
   governing this area.
3. **Live state (catches what source-reading can't).** Inspect the ACTUAL configuration/state the
   feature uses (config files, environment, data fixtures, deployed values), not the defaults you
   assume from the source. Dump per-instance values to a scratch file and Read it when they are
   nested or numerous. Real config shapes the design (what's data-driven already, what's hard-coded).
4. **Logs / git.** How does it behave now? `git log --oneline -15` on the area for recent intent +
   who depends on it.

Output of this phase: a crisp current-state picture + the constraints (perf budget, backward-compat,
consumer ergonomics) the improvement must respect.

## Phase 2: Frame the improvement

For substantial work, preserve the owner's ask in `docs/tasks/<slug>/<YYYY-MM-DD>-brief.md`, unedited,
with later thoughts under dated additions. For a small bounded improvement, a concise task checklist
preserving the requirements is sufficient; the brief/manifest references below then refer to it. Use
that record for acceptance. **If the ask was dictated**, one transcription-glossary line goes BESIDE
the verbatim text (never a correction inside it), mapping each speech-to-text artifact to the term it
meant.

Then pin down:
- **Problem / opportunity** — what's lacking or what value the change adds.
- **Goals** and explicit **Non-goals** — the scope boundary (prevents creep).
- **Success criteria** — how we'll know it's actually better (user-facing, perf, or DX), each number
  marked measured (by what, when), inherited (from where) or inferred.
- **Constraints** — perf budget, backward-compat with data/consumers, existing conventions, etc.

## Phase 3: Write the improvement-design doc

Create `docs/tasks/<slug>/design.md` (`status: design`, `size: XS|S|M|L`, `crew: light|standard|heavy`
(state it only when it is not the default `standard`; workload intent for delegated work, per
`CLAUDE.md`, not a model pin), `systems: [...]`, full frontmatter per `.claude/rules/docs.md`). For an
explicitly interactive design or a deep interview, walk the unanswered decisions with
`socratic-loop.md` and keep its edits-log; otherwise record decisions directly. Where the blast-radius
2-of-3 gate fires (an irreversible schema/data/API change, a multi-module contract, a real
alternative) record an inline `## Decision: <title>` block (0 to 2 typical, not a tree). Add a
`## Contract` section ONLY when the rework changes a surface (new public function/API signature,
configuration keys, a persisted-data schema, or a data-version bump plan with migration handling),
derived from the design, gated on "does this touch stored/serialized state?". The `design.md`
improvement spec is the lifecycle anchor.

`docs/` is task-first, so this improvement's handoffs / separate reviews / findings go into the SAME
`docs/tasks/<slug>/` folder, not a type folder (see `.claude/rules/repo-layout.md` and
`docs/README.md`). Write the doc in coherent chunks suited to its size; a skeleton or per-section
write is optional when it helps editing. Match the doc's length to the improvement: cover the
substance, but a section with nothing real to say gets one line or is dropped, never three
paragraphs restating the current state. Sections:

- **Requirements manifest** — the ask split into the smallest units that can independently be true
  or false, each row carrying the owner's EXACT words: `ID | From the ask (verbatim) | Status | Basis |
  Where`. Statuses `open · in-design · in-task · done · placeholder · deferred · dropped`; implicit
  rows get a trailing `i` and go to the interview, not to your judgement. **Only the owner sets
  `dropped`, and only with a quote of them saying so; silence cancels nothing.** `deferred` is yours
  to decide and lands in the ship report. Same rules as `/sup-design-feature` §0, which states them
  in full.
- **Current state** — concise summary from Phase 1 WITH real config values (a table), and the
  contracts/behavior that must keep working.
- **Goals / Non-goals / Success criteria.**
- **Proposed design** — the enhancement, and HOW it integrates with the existing system (new vs
  modified classes/modules/configs, data-driven where possible, where it slots in). When it reuses a
  callable, quote its signature from source with `file:line`.
- **Alternatives considered** — with tradeoffs; recommend one and say why.
- **Architecture** — SOLID / dependency direction / extends-existing-pattern vs new pattern
  (deviations need justification). Keep it the smallest design that hits the goals.
- **Implementation plan** — numbered steps with `file:line` / paths, which build targets or
  configurations each step affects (build every target a changed contract is consumed in), and
  commit slicing.
- **Risk & impact** — regression surface, perf cost, data/migration, rollback.
- **Verification plan** — the checks that observe each changed behavior (+ optional instrumentation
  logs), and the acceptance criteria.
- **Open questions for the owner** — the decisions only the owner can make (design choices, scope,
  priorities, UX direction). Phrase them so a one-line answer unblocks each.

## Phase 4: Review the relevant risks

Review for concrete gaps and architecture risks. When several independent reviewers are selected
below, launch them together in one message; do not create a panel merely because this phase exists.

A written `design.md` always gets the clean-context paraphrase check: dispatch
[`design-paraphraser`](../../agents/design-paraphraser.md) with the design path alone and compare its
return with the brief yourself (`development-workflow.md` §3). Sort every finding as fix, contest,
escalate or decline by the rules there.

When ambiguity needs an independent pass, dispatch
[`design-clarifier`](../../agents/design-clarifier.md) in **Mode A** over the written `design.md` (it
Reads the doc itself; inline nothing). Close-or-defer every ambiguity it returns, zero dangling. At
`hard`, also run its Mode-B failure-mode pass and fold the sharpest vector into Risk & impact.
**Pass the `<date>-brief.md` path too, with the coverage half:** read the brief FIRST, build its own
list of what the brief asks for, THEN read the manifest and report where the two disagree. The
manifest is our claim about the ask, not evidence about it; a reader who starts from our list can
only confirm it.

For high-risk changes or explicit deep review, select an independent reviewer for the actual risk.
Otherwise review locally unless another perspective resolves a concrete uncertainty. These routes are
options, not a required panel:

- Architecture / contracts / coupling -> `software-architect`
- Test strategy -> `test-automation`
- A domain risk -> the project's specialist for that system (see `.claude/agents/_index.md`)
- **Right-sizer / ROI (advisory)** -> a `software-architect` brief when scope is disputed: flags where
  the design is the wrong size in EITHER direction (over-built OR under-built), recommends
  defer-with-a-trigger over delete, and frames every scope finding as an OPTION for the owner, never a
  mandatory cut.

For a large / cross-cutting improvement, delegate the whole review to `/sup-design-review <path>`
(which adds the `design-critic` coherence pass over the edits-log) instead of hand-picking.

Use the file-handoff + ledger discipline in
[`.claude/docs/subagent-orchestration.md`](../../docs/subagent-orchestration.md): the design doc is
already the shared brief (pass its PATH, never paste it), each reviewer RETURNS its grade and compact
findings as text, you save each return to `<scratch>/sup-improve-<slug>/<role>-findings.md`, and a
`progress.md` ledger tracks the reviewers so a crash never re-runs a finished one. Pick
each reviewer's model by capability (a stronger one for ambiguous or high-risk review), resolved from
the current host, not a name pinned in this skill.

Each prompt MUST be self-contained (the agent has none of this conversation):
- Doc path + the specific source files / configs (absolute paths).
- The improvement + current-state in 3-5 lines.
- What to stress: missing cases / edge conditions, integration + regression risk, a SIMPLER
  alternative, architecture (SRP, coupling, extensibility), perf cost, testability.
- "This is a REVIEW task — do NOT write code. **Grade the design (A+..C)**, list the gaps and concrete
  improvements that would raise the grade, flag scope creep, and call each open decision. Label each
  claim measured, inherited or inferred. Signal over length. Return your grade and the findings as
  text."

## Phase 5: Resolve material findings, then honor the approval boundary

- Read the reviewers' `*-findings.md` files and fold every actionable finding into the doc; resolve
  what you can. If a reviewer exposed a fundamental gap, iterate the affected section and (for big
  gaps) re-review just that part.
- Append a **Review log (YYYY-MM-DD)** with each reviewer's grade/verdict (or "self-review" for a
  low-risk plan) and the one-line summary of what changed because of it.
- **Make requirements traceable before presenting:** resolve each row or mark it explicitly `open`
  with its impact and the owner decision needed. Open decisions may appear in the proposal; stop
  before dependent implementation, not before presenting the decision. Deferred/dropped requirements
  retain their reasons and the owner's authorizing words.
- Present to the owner: the improvement in 2-3 lines, the doc link, the review grades, and the
  **Open Questions for them to answer**. For a plan-only request or semi mode, **STOP** for design
  approval. If implementation is already authorized and no required decision is pending, continue
  within that authorization; do not request the same permission again. Update the task record, and
  `production/session-state/active.md` only when it belongs to this task.
- Add instrumentation logging (`[LOG_CATEGORY_PREFIX]` categories) only if needed to understand
  current behavior or to let the owner validate after implementation. Don't burn a build cycle to
  prove the obvious.

## Rules

- **Understand before you change.** Read the existing system yourself; respect why it's built that
  way; write down the contracts that must keep working.
- **Confirm with real data.** Inspect the actual configs / state before trusting source defaults; it
  shapes the design (what's already data-driven vs hard-coded).
- **Extend, don't fork.** Prefer extending an existing pattern over inventing a parallel one; prefer
  the RIGHT-SIZED design that meets the goals without forcing an expensive rework later (the
  right-sizer guards both over- and under-building; scope cuts are options for the owner, not
  mandates).
- **For a plan-only request, the doc is the deliverable; STOP there.** Authorized implementation then
  follows the normal build and verification discipline: the checks that observe the changed behavior,
  never a weakened one.
- **Open questions are for the owner.** Pause for their answers rather than guessing scope, priority,
  or UX direction.
- Clean up scratch files; never commit them.
