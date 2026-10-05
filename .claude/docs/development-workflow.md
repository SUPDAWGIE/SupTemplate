# Development workflow: request to verified delivery

`CLAUDE.md` owns task-relevant reading, delegation, model selection and verification. This document
describes the project lifecycle; read the sections the current task needs. `/sup-autopilot` controls
approval cadence. The owner's current request and prior approval decide the stopping point.

## Scope and modes

- `size: XS | S | M | L` describes coordination needs. Infer it from dependencies and risk; no size
  defaults to a mandatory M-sized process. A small edit needs a short plan, not a feature dossier.
- Interview depth (easy / medium / hard, [`interview-depth.md`](./interview-depth.md)) describes how
  far to explore unresolved product choices. Ask useful questions, without a quota. Honor an
  explicit request for a deep interview.
- `crew: light | standard | heavy` describes workload intent as defined in `CLAUDE.md`. It does not
  select a provider or model, create a reviewer floor, or require a subagent.
- `/sup-autopilot semi` keeps one design approval; `full` permits evidence-grounded assumptions
  within scope; `manual` keeps the applicable design / contract / task-map discussions. Existing
  approval carries forward. Implementation and repairs within the approved scope do not ask at each
  edit.

## Entry points

| Request | Route |
|---|---|
| Unclear destination | `/sup-spec` to resolve the material unknowns |
| New feature design | `/sup-design-feature` |
| Improvement of an existing system | `/sup-improve` |
| Investigate a defect or implement a requested fix | `/sup-diagnose` (honor plan-only versus fix intent) |
| Review of an existing design | `/sup-design-review` |
| End-to-end delivery with fewer approval pauses | `/sup-autopilot [full\|semi\|manual]` |
| Trivial edit or exact-symbol question | Work directly |

## 0. Read context

Read the named source and applicable rules. Use the wiki index or semantic retrieval for project
decisions and unfamiliar concepts, and recent context only when relevant. Do not load the whole wiki
before an exact-symbol search or a typo fix.

## 1. Resolve intent

Establish the desired result and what would prove it. Ask only for unresolved decisions affecting
scope, correctness or taste. In full mode record material assumptions and their source. Confirm that
an existing API, setting or mechanism can implement a promised choice, or state that the new
capability is part of the design.

## 2. Design

For substantial features and multi-step improvements, keep the original request in
`docs/tasks/<name>/<date>-brief.md` and the implementation design in `docs/tasks/<name>/design.md`.
Non-feature work can use its `README.md` or plan; an already approved concrete proposal is valid
input. Small changes may use an inline plan. Missing ceremony alone does not block authorized work
when intent and acceptance are clear.

Capture behaviors, relevant constraints, acceptance evidence, dependencies, risks and open
decisions. A program needs a requirement manifest; a short task can use a checklist. Keep one
identity per requirement (`AC-1`, `R3`, …) and derive counts from it. Only the owner drops a
requirement; record their words. Silence never cancels one. Keep constraints separate from
requirements that represent new work.

Numerical acceptance criteria name their subject, measurement window and statistic, and have a
feasible baseline. Do not invent thresholds or present estimates as measurements.

## 3. Clarify and review the design

Use independent review for high-risk changes (persisted state, concurrency, cross-system contracts),
program-sized designs, or explicit deep-review requests. Choose the reviewer for the unresolved
failure mode: ambiguity (`design-clarifier`), coherence (`design-critic`), architecture
(`software-architect`) or a domain risk. There is no minimum panel. Low-risk designs may use a
focused self-review.

Resolve findings or record an explicit deferral and its effect on acceptance. A failed requirement
blocks dependent work; independent items may continue. Nobody silently drops a requirement or turns
a failed check into a pass by weakening it. A failed gate closed by a written explanation stays a
deferral until the explanation names the value that would pass and whether it is reachable.

## 4. Contract, when the surface changes

Record changed public signatures, configuration keys, data schemas, file formats and
ownership/lifetime boundaries. A persisted-data or schema version change includes compatibility and
migration handling, even in a small task; changing the live version stays an authorization boundary.
Use a diagram when it clarifies interactions, not as a required section.

Record significant decisions inline: the real alternatives, the reason for the choice and its
consequences. Use `/sup-architecture-decision` only for a decision that outlives the task.

## 5. Task map, when dependencies need one

List deliverable, dependencies, exact output ownership and completion evidence for each unit. Use a
DAG only when it helps. Implement directly unless a substantial independent track or an independent
review warrants delegation; for actual fan-out read the pattern in
[`subagent-orchestration.md`](./subagent-orchestration.md). Disjoint code/doc work can run in
parallel; work on one shared stateful tool cannot.

A long multi-wave run, or an owner request, may use the `run-dashboard` extra. Its state must reflect
actual progress. A task-local plan is enough for smaller work; do not add duplicate ledgers merely
for a phase transition.

## 6. Implement and verify

Carry the authorized scope through implementation, relevant checks and repairs. Match the evidence
to the changed behavior:

| Change | Evidence |
|---|---|
| Documentation, prompts, configuration | Links and metadata resolve, config validates, a realistic behavior check where routing matters |
| Code logic | `[BUILD_COMMAND]` for the target the code runs in, the affected tests from `[TEST_COMMAND]`, the fast suite when shared logic may be affected |
| Scripts and tooling | The affected script tests and the real supported entry point, on disposable fixtures |
| Runtime integration | The main path and the failure edges in a real run; the full integration tier when its coverage is needed |
| Visual output | Render it and inspect it against the intended state; a tool's own read-back is not proof |
| Performance-sensitive behavior | A representative measurement against the stated budget; mark an estimate as an estimate |

Regression tests suit reproducible logic defects; pin the test RED before the fix when practical. A
script, config or content defect may need another decisive reproduction. State the check before
mutation, then show the result. Do not require a test that mirrors the implementation or an
arbitrary scenario count. Never weaken a failed assertion to pass.

Repeat affected checks after repairs. Broaden verification for new failures, changed dependencies or
unresolved risks; do not repeat a green suite because a phase, subtask or chat ended. Preserve other
tasks' uncommitted work.

## 7. Review implementation

Trace the requested behaviors to actual changes and evidence, then inspect invariants, failure paths
and regressions. For explicit code review use `/sup-code-review`. High-risk changes and substantial
multi-step delivery get an independent reviewer; low-risk work can use a focused self-review. A
finding names concrete source or rendered evidence and separates observation, interpretation and
remedy.

Send blocking findings back with the failed acceptance condition and the evidence. Recheck the repair
and its regression surface; do not reopen settled work for unrelated craft preferences. A required
external review records a clear verdict (`### Verdict: APPROVE` or `REQUEST_CHANGES`).

## 8. Deliver

Report the completed scope, the checks and the remaining limitations. For substantial multi-step
deliveries keep **blind acceptance**: give a clean-context checker the original brief, the actual
source and artifacts, and how to run the relevant checks. Withhold the design, manifest, task map
and earlier review conclusions, with an explicit instruction not to read those records. Its
independence is the point.

The checker reports each original requirement as implemented, partial or not implemented, with
observed evidence. It inspects disk state and runs the relevant path where it can; when execution is
unavailable it reports that boundary instead of passing source inspection off as runtime proof.
Compare its verdict to the manifest and fix or report every disagreement. Low-risk short edits need
no second acceptance agent.

Build, automated tests, runtime checks, owner taste approval and owner-only checks (feel, ergonomics,
device-only behavior) are separate facts; mark owner-only checks `owner-deferred` and never claim
them.

When the scoped work is complete, fold durable knowledge into its owning wiki page or rule, update
any roadmap entry, and archive the closed task record under `docs/_archive/tasks/`. Commit only the
task's explicit paths when committing is authorized, with `Spec` / `AC` / `Fix` trace trailers
where they apply (see `/sup-commit`). Publishing and live version bumps stay separate authorization
boundaries.

Read specialized procedures only when needed: [`interview-depth.md`](./interview-depth.md) for deep
interviewing, [`context-management.md`](./context-management.md) for resumption,
[`subagent-orchestration.md`](./subagent-orchestration.md) for delegation.
