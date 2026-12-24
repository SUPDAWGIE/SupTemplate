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
- A long-running host mode changes how long the agent can work, not what is approved. Keep the
  observable goal, constraints, remaining evidence and stopping conditions in the task record.
  Revisit a failed approach when a new attempt can produce different evidence, and continue
  independent work when one requirement is blocked.
- `/sup-autopilot semi` keeps one design approval; `full` permits evidence-grounded assumptions
  within scope; `manual` keeps the applicable design / contract / task-map discussions. Existing
  approval carries forward. Implementation and repairs within the approved scope do not ask at each
  edit. `review=deep` is a separate design-review depth that combines with any mode (§3).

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
scope, correctness or taste, in rounds per [`ask-style.md`](./ask-style.md): facts are looked up,
decisions are asked, each with a recommended answer. In full mode record material assumptions and their source. Confirm that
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

**The paraphrase check** is the one stated exception to "no minimum panel". Whenever a run writes a
`design.md`, the `design-paraphraser` agent reads it in clean context before the owner approves it (in
`full`, before implementation) and restates what it proposes and how the existing system works, per
the design. It never sees the owner's brief; the author compares the paraphrase with the brief (or
with the design's own stated goal when there is none, said so), and a mismatch is a finding fixed
before the owner is asked. A section the paraphraser cannot restate is a gap in the document, not in
the reader. Inline plans for small changes skip this check.

**Sort every design finding into one of four:**

- **fix**: the finding is valid; change the document.
- **contest**: the finding is wrong, and the author cites evidence the reviewer could read (a file and
  symbol, or a decision recorded in the design). "It was intentional" is not evidence.
- **escalate**: the finding is wrong only by knowledge outside every file the reviewer could read (an
  owner ruling, a verbal decision). It joins an owner stop the mode already has and never adds one; in
  `full` it becomes a recorded assumption with its source.
- **decline**: a nit, or a gap only a clean-context agent would have; recorded with the reason and not
  fixed. A Blocker is never declined.

The author wrote the document, so a wish to contest is not evidence. Never contest a comprehension
gap: if a fresh reader could not follow the design, the design lacks context. Do not silently change a
finding's severity; a wrong severity is contested like a wrong finding.

When a design is reviewed more than once, contested, escalated and declined findings stay settled: a
later reviewer raising the same issue about the same text does not reopen them. A fixed finding is not
settled: raised again there, the fix failed and it reopens. **Churn** is a new finding at the place of
an applied fix that reverting the fix would resolve; it stops the review loop.

**`review=deep`** (a `/sup-autopilot` argument, opt-in) repeats the review in rounds, each through
`/sup-design-review` with the same picked reviewers plus `design-paraphraser` on the revised design. A
round is clean when no unsettled MUST, Blocker or Major finding is left and no reviewer is `NOT RUN`.
The loop ends after two clean rounds in a row, at most three rounds. On the cap or churn, `semi` and
`manual` bring the open findings to the design gate; `full` keeps the version with more evidence,
records the trade-off as an assumption and reports it.

Resolve findings or record an explicit deferral and its effect on acceptance. A failed requirement
blocks dependent work; independent items may continue. Nobody silently drops a requirement or turns
a failed check into a pass by weakening it. A failed gate closed by a written explanation stays a
deferral until the explanation names the value that would pass and whether it is reachable.

## 4. Contract, when the surface changes

Record changed public signatures, configuration keys, data schemas, file formats and
ownership/lifetime boundaries. A persisted-data or schema version change includes compatibility and
migration handling, even in a small task; changing the live version stays an authorization boundary.
Use a diagram when it clarifies interactions, not as a required section.

A contract that many zones use (a public signature, a config key, a schema, a file path others read)
changes in three green steps: add the new beside the old and keep both working; migrate the callers
zone by zone; remove the old once nothing uses it. A unit that changes the shared thing alone breaks
every zone it did not touch, and one that changes everything at once is too big to turn green.

Record significant decisions inline: the real alternatives, the reason for the choice and its
consequences. Use `/sup-architecture-decision` only for a decision that outlives the task.

## 5. Task map, when dependencies need one

List deliverable, dependencies, zone (the directories or modules the unit owns: its exact output
ownership) and completion evidence for each unit. Use a DAG only when it helps. Implement directly
unless a substantial independent track or an independent review warrants delegation; for actual fan-out read the pattern in
[`subagent-orchestration.md`](./subagent-orchestration.md). Disjoint code/doc work can run in
parallel; work on one shared stateful tool cannot.

A unit handed to a delegate leaves it no design choice: the schema, signature, error policy or
user-visible behavior it needs is decided in the design or the unit brief. A delegate that would have
to choose one returns the question instead; the controller batches it for the owner, or in `full`
records an assumption and continues. A delegated unit also names its review (a point review before
landing, or the final review only; §7) and its capability tier: strong for foundation, risky or
unfamiliar-integration units, standard for a well-specified slice over settled boundaries. A unit that
failed once relaunches on the strong tier.

Size a unit for about 200 to 250K tokens of work. Past that, every call re-reads a very large context,
so split the unit or hand it off early. Merge only units so thin that a delegate's start-up cost would
dominate. (Thresholds inherited from the source project's transcript measurements; measure your own
runs with `scripts/measure_run.py`.)

When the `run-dashboard` extra is installed, every AutoPilot run starts it, and so does any other run
the owner asks to track; the multi-step design skills pass their own `--flow`. After a handoff the fresh
context keeps updating the run ID the handoff names. Its state must reflect actual progress. Without
the extra, a task-local plan is enough; do not add duplicate ledgers merely for a phase transition.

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

For a reproducible defect prefer a failing check before the fix. A script, config or content defect may
need another decisive reproduction. Before an expensive retry, name a result that would falsify the
diagnosis. For a scenario, verify that a known-good case reaches the same path with the same setup, and
that the stimulus or injected failure actually took effect: a failed control calls for a fixture repair
or another measurement, and leaves the claim inconclusive. Do not require a test that mirrors the
implementation or an arbitrary scenario count. Never weaken a failed assertion to pass.

Repeat affected checks after repairs. Broaden verification for new failures, changed dependencies or
unresolved risks; do not repeat a green suite because a phase, subtask or chat ended. Preserve other
tasks' uncommitted work.

## 7. Review implementation

Trace the requested behaviors to actual changes and evidence, then inspect invariants, failure paths
and regressions. For explicit code review use `/sup-code-review`. High-risk changes and substantial
multi-step delivery get an independent reviewer; low-risk work can use a focused self-review. A
finding names concrete source or rendered evidence and separates observation, interpretation and
remedy.

In a multi-unit delivery, review where it pays. A point review before landing covers foundation units
(a shared module, schema or interface later units build on) and risky units (persisted state,
concurrency, cross-system contracts, security, deletion or migration, anything outward-facing). Other
units land on green checks, and one final review of the whole delivery covers them. It gets the earlier
nonblocking findings as items to confirm or drop, not as conclusions, and sorts every finding into
**fix now** (bounded, and cheaper to close than to leave), **report**, or **drop** (taste, or code that
is gone). A security finding is never dropped, and a defect repeated in three or more units is fix now.
All fix-now findings become one repair unit with its own checks.

Send only blocking findings to a repair, verbatim, with the failed acceptance condition and the
evidence; a nonblocking finding waits for the final review. A repaired unit gets at most two re-reviews,
scoped to the repair diff. Another bypass of the same condition counts as not closed, not as a new
finding; what is still open after the second re-review goes to the report with its reproduction, unless
it is a red check or an undelivered requirement. Do not reopen settled work for unrelated craft
preferences. A required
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
It also checks that the result does not live only on this PC: an untracked or uncommitted file the
deliverable needs is a finding. For a script or tool deliverable it runs the relevant tests from a
read-only `git archive HEAD` export in the scratchpad once the work is committed. Compare its verdict to the manifest and fix or report every
disagreement. Low-risk short edits need no second acceptance agent.

Build, automated tests, runtime checks, owner taste approval and owner-only checks (feel, ergonomics,
device-only behavior) are separate facts; mark owner-only checks `owner-deferred` and never claim
them.

At delivery the task record ends with three short lists: **Settled** (decisions, in the owner's words,
that a later run must not reopen), **Not done** (deferred requirements and failed units, each with its
reason) and **Known bugs** (open findings and acceptance mismatches). A later run on the task reads them
first, offers the Not done items to the owner once and never takes them on silently.

When the scoped work is complete, fold durable knowledge into its owning wiki page or rule, update
any roadmap entry, and archive the closed task record under `docs/_archive/tasks/`. Commit only the
task's explicit paths when committing is authorized, with `Spec` / `AC` / `Fix` trace trailers
where they apply (see `/sup-commit`). Publishing and live version bumps stay separate authorization
boundaries.

Read specialized procedures only when needed: [`interview-depth.md`](./interview-depth.md) for deep
interviewing, [`context-management.md`](./context-management.md) for resumption,
[`subagent-orchestration.md`](./subagent-orchestration.md) for delegation.
