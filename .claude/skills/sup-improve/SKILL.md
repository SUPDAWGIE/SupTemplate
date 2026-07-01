---
name: sup-improve
description: "Use when the user wants to \"improve / enhance / extend / rework / add to our X feature\" (an EXISTING system) and wants a reviewed, approved improvement-design doc (not an implementation). For BUGS use /sup-diagnose; for brand-new greenfield features use /sup-design-feature."
argument-hint: "<existing feature/system + the improvement goal> [--depth easy|medium|hard]"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent
---

When invoked as `/sup-improve <feature + goal>`:

The standard "investigate the existing system -> design the improvement -> multi-agent
review -> refine to A+ -> you approve" loop. The deliverable is a reviewed, approved
improvement-design doc with an implementation plan. **Do NOT implement** until the user
approves the doc and answers its open questions.

Sibling skills (pick the right one): **`/sup-diagnose`** = something is broken (bug ->
root cause -> fix plan). **`/sup-design-feature`** = brand-new greenfield feature. **`/sup-design-review`**
= the clean-context clarify + critic + specialist review pass on an existing doc — this skill uses it
as its Phase 4. **`/sup-spec`** routes you if unsure. **`/sup-improve`** (this) = evolve an EXISTING system,
investigation-heavy, multi-agent-hardened, user-gated.

This is the **rework lane** of the gated pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md); it shares the question
engine in `.claude/docs/` with `/sup-design-feature`: [`ask-style.md`](../../docs/ask-style.md),
[`socratic-loop.md`](../../docs/socratic-loop.md), [`interview-depth.md`](../../docs/interview-depth.md),
[`ambiguity-checks.md`](../../docs/ambiguity-checks.md). The one inversion vs greenfield: the
context preload (Phase 1) is **mandatory**, so the interrogation is grounded in existing constraints,
not a blank slate.

## Depth dial (optional `--depth easy|medium|hard`, default medium)

Per [`interview-depth.md`](../../docs/interview-depth.md): scales how much this skill ASKS vs DECIDES
and the Phase 4 review weight. Phases 1-3 completeness (the coverage floor + the always-on invariant
checklist) stays fixed at every level. Default medium; the user wants MORE questions, so don't suppress
the engine.
- **easy** — auto-decide reversible scope, surface an **Assumptions** ledger for one batch-veto; Phase 4 = a single `software-architect` review.
- **medium** (default) — the flow below: the Socratic walk + a targeted specialist fan-out for the systems actually touched + the clean-context clarify sweep.
- **hard** — delegate the whole review to `/sup-design-review` (clarify + critic + specialist panel) + a deeper Alternatives-considered section + the failure-mode pass. Use for cross-cutting reworks.
Size (XS/S/M/L) is the orthogonal ceremony knob (frontmatter on `design.md`): bigger = more sections + the contract/task-map stages, not more paperwork.

Guiding principle: **understand before you change.** Read the existing implementation
yourself, learn WHY it's built the way it is, and write down what must keep working. The
improvement extends the system; it does not quietly break its current behavior.

## Phase 1: Investigate the existing system (understand what's there, and why)

Same evidence sources as `/sup-diagnose`, but the goal is comprehension + extension
points, not a root cause. Stop once you genuinely understand the current design.

1. **Source.** Locate and READ the current implementation yourself (Glob/Grep -> Read).
   Map the classes/modules, the data flow, the public surface, and the **extension points** the
   improvement will hook into. Note the existing behavior and contracts you must NOT break.
2. **Docs.** Read the project context anchor, the relevant domain index / module docs, and the
   feature's existing design doc — it often already has a roadmap or PARKED phases that this
   improvement should fold into rather than duplicate. Check `.claude/rules/*.md` for the gotchas
   governing this area.
3. **Live state (catches what source-reading can't).** Inspect the ACTUAL configuration/state the
   feature uses — config files, environment, data fixtures, deployed values — not the defaults you
   assume from the source. Real config shapes the design (what's data-driven already, what's
   hard-coded).
4. **Logs / git.** How does it behave now? `git log --oneline -15` on the area for recent
   intent + who depends on it.

Output of this phase: a crisp current-state picture + the constraints (perf budget, backward-compat,
DX ergonomics) the improvement must respect.

## Phase 2: Frame the improvement

Before designing, pin down:
- **Problem / opportunity** — what's lacking or what value the change adds.
- **Goals** and explicit **Non-goals** — the scope boundary (prevents creep).
- **Success criteria** — how we'll know it's actually better (user-facing, perf, or DX).
- **Constraints** — perf budget, backward-compat with data/consumers, existing conventions, etc.

## Phase 3: Write the improvement-design doc

Create `docs/tasks/<slug>/design.md` (`status: design`, `size: XS|S|M|L`, `systems: [...]`, full
frontmatter per your project's docs rule). Walk the decisions with the Socratic 4-state
machine (`socratic-loop.md`), keep the edits-log, and where the blast-radius 2-of-3 gate fires (an
irreversible schema/data/API change, a multi-module contract, a real alternative) record an inline
`## Decision: <title>` block (0 to 2 typical, not a tree). Add a `## Contract` section ONLY when the
rework changes a surface (new public function/API signature, a persisted-data schema, or a
data-version bump plan), derived from the design, gated on "does this touch stored/serialized state?".
The `design.md` improvement spec is the lifecycle anchor.
`docs/` is task-first, so this improvement's handoffs / separate reviews / findings go into the
SAME `docs/tasks/<slug>/` folder, not a type folder (see `.claude/rules/repo-layout.md` if present).
Write incrementally (skeleton headers first, fill section by section) per
[`.claude/docs/context-management.md`](../../docs/context-management.md). Sections:

- **Current state** — concise summary from Phase 1 WITH real config/asset values (a table),
  and the contracts/behavior that must keep working.
- **Goals / Non-goals / Success criteria.**
- **Proposed design** — the enhancement, and HOW it integrates with the existing system
  (new vs modified classes/modules/configs, data-driven where possible, where it slots in).
- **Alternatives considered** — with tradeoffs; recommend one and say why.
- **Architecture** — SOLID / dependency direction / extends-existing-pattern vs new pattern
  (deviations need justification). Keep it the smallest design that hits the goals.
- **Implementation plan** — numbered steps with `file:line` / paths, and commit slicing.
- **Risk & impact** — regression surface, perf cost, data/migration, rollback.
- **Verification plan** — how the user validates it (+ optional instrumentation logs),
  acceptance criteria.
- **Open questions for you** — the decisions only the user can make (design choices, scope,
  priorities, UX direction). Phrase them so a one-line answer unblocks each.

## Phase 4: Multi-specialist subagent review (gaps + architecture -> A+)

The point the user emphasized: get agents to **find gaps and possible issues and raise the
plan to an A+ grade with sound implementation + architecture.** Launch reviewers **in one
message** (parallel).

**The clean-context clarify sweep (the crown jewel) runs alongside the specialists:** dispatch a
clean-context reviewer in **ambiguity-hunt mode** over the written `design.md` (it Reads the doc
itself — inline nothing). Close-or-defer every ambiguity it returns, zero dangling. At `hard`, also
run its failure-mode pass and fold the sharpest vector into Risk & impact. For a large/cross-cutting
rework, delegate the whole pass to `/sup-design-review`.

**`software-architect` is mandatory.** Add specialists by area (pick the ones your project defines),
plus a right-sizer pass:

- Test strategy -> a test/QA specialist
- Any project-specific domain specialist for the systems the improvement touches
- **Right-sizer / ROI (advisory)** -> a second `software-architect` brief: flags where the design is the wrong size in EITHER direction (over-built OR under-built), recommends defer-with-a-trigger over delete, and frames every scope finding as an OPTION for the user, never a mandatory cut.

For a large / cross-cutting improvement, delegate the whole review to
`/sup-design-review <path>` instead of hand-picking.

Use the file-handoff + ledger discipline (write the design doc's PATH, never paste it): each
reviewer WRITES its full review to `<scratch>/improve-<slug>/report-<role>.md` and RETURNS only its
grade + a 3-line summary + that path, and a `progress.md` ledger tracks the reviewers so a crash never
re-runs a finished one.

Each prompt MUST be self-contained (the agent has none of this conversation):
- Doc path + the specific source files / configs (absolute paths).
- The improvement + current-state in 3-5 lines.
- What to stress: missing cases / edge conditions, integration + regression risk, a SIMPLER
  alternative, architecture (SRP, coupling, extensibility), perf cost, testability.
- "This is a REVIEW task — do NOT write code. **Grade the design (A+..C)**, list the gaps and
  concrete improvements that would raise the grade, flag scope creep, and call each open
  decision. Signal over length. Write the full review to the report path you were given and
  return only your grade + a 3-line summary + that path."

## Phase 5: Refine to A+, then gate on user approval

- Read the reviewers' `report-*.md` files and fold every actionable finding into the doc;
  resolve what you can. If a reviewer exposed a fundamental gap, iterate the affected section
  and (for big gaps) re-review just that part.
- Append a **Review log (YYYY-MM-DD)** with each reviewer's grade/verdict and the one-line
  summary of what changed because of them.
- Present to the user: the improvement in 2-3 lines, the doc link, the review grades, and the
  **Open Questions for them to answer**. Then **STOP** — do not implement until the user
  approves the doc and answers the questions. Update `production/session-state/active.md`.
- Add instrumentation logging only if needed to understand current behavior or to let the user
  validate after implementation. Don't burn a build cycle to prove the obvious.

## Rules

- **Understand before you change.** Read the existing system yourself; respect why it's built
  that way; write down the contracts that must keep working.
- **Confirm with real data.** Inspect the actual configs / state before trusting source defaults —
  it shapes the design (what's already data-driven vs hard-coded).
- **Extend, don't fork.** Prefer extending an existing pattern over inventing a parallel one;
  prefer the RIGHT-SIZED design that meets the goals without forcing an expensive rework later (the right-sizer guards both over- and under-building; scope cuts are options for the user, not mandates).
- **The doc is the deliverable; STOP there.** Implementation is a separate, explicitly-
  requested step, then it follows the normal build/test discipline.
- **Open questions are for the USER.** Pause for their answers rather than guessing scope,
  priority, or UX direction.
- Clean up scratch files; never commit them.
