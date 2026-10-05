---
name: sup-autopilot
description: "Carry a task through design, implementation and verification. Use for explicit AutoPilot or end-to-end execution requests; supports full, semi and manual modes."
argument-hint: "[full|semi|manual] <task>"
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent, AskUserQuestion
---

# AutoPilot

Complete the requested outcome using the applicable parts of
[development-workflow.md](../../docs/development-workflow.md). `CLAUDE.md` owns reading, delegation,
model and verification policy. AutoPilot changes approval cadence, not those policies.

## Modes

| Mode | Product decisions |
|---|---|
| `semi` (default) | Resolve material unknowns and obtain design approval once; then implement, verify and repair autonomously |
| `full` | Make evidence-grounded assumptions within scope and record them; no routine product approval pauses |
| `manual` | Discuss the design, contract and task-map boundaries that apply; approved implementation and repair proceed without per-edit approval |

Announce the mode once. An explicit mode wins; later switches affect remaining work. Honor the
actual request: a plan-only request stops at the plan, and approval already supplied is not
requested again. Silence is not approval. Ask only for missing decisions that affect the result; do
not invent a question quota.

## Execution

- Establish the deliverable, relevant constraints and evidence of completion. Preserve the owner's
  requirements; only the owner drops one. For substantial work keep the original brief and
  requirement status in the task record (`docs/tasks/<name>/`).
- Read the source needed for this task. Confirm an existing mechanism before promising to use it; new
  mechanisms belong explicitly in the design.
- Implement directly unless an independent track or review warrants delegation. For delegates use
  the capability-based model selection in `CLAUDE.md`; `crew` is workload intent, not a model pin or
  an obligation to delegate. Keep the owner's main-session selection.
- Continue through relevant checks and repairs. Use independent review for the risks defined in
  `CLAUDE.md`; substantial multi-step delivery keeps blind acceptance against the original brief. Do
  not rerun passing checks merely to cross a phase boundary.
- Keep useful progress updates during sustained work. Name actual outcomes and remaining
  uncertainty. A failed item blocks its dependents, not unrelated work; deferral never silently
  satisfies a requirement.

## Authorization and shared work

All modes preserve the user's scope. Ask before destroying someone else's uncommitted work,
rewriting shared history, publishing (push, release, deploy), or changing a live persisted-data
version without explicit authorization. Owner taste approval stays the owner's decision. Reversible
edits within the approved scope and repairs to this run's work proceed without renewed permission.

Parallel sessions may share this checkout: follow the git invariants in `.claude/critical-rules.txt`
and touch only this task's files. If a project tool coordinates shared resources (a lock, a lease, a
claim registry), acquiring it is a procedure, not an approval gate: wait and resume on contention.
Never print or record secrets.

## Tracking and completion

A short task needs a concise plan and completion evidence. Use a task map for dependencies. A long
multi-wave run may use the `run-dashboard` extra when it is enabled (see `extras/run-dashboard.md`):
keep the returned run ID and pass it on every update. Never report a run finished before repairs
and required checks finish.

Report what changed, the relevant verification, and the remaining blockers or owner-only
validation. Mark owner-only checks `owner-deferred`. Commit only this task's paths when committing is
part of the authorized workflow; publishing stays a separate boundary. If tooling or workflow
friction cost retries, file one short report in `docs/feedback/`.

## Repair handoffs

When a delegated phase returns a blocking finding, send the original author the failed acceptance
condition and the relevant evidence. Ask for the cause in one sentence before the fix, then an
updated file and verification report. A weakened or deleted assertion does not resolve the finding.

Keep an ordinary repair in the author's existing context. If that context is stuck or lacks the
required information, hand off with the failure evidence and a changed approach; repeating the same
request is not progress. Record the handoff in the task map.

The independent reviewer rechecks the named findings against the repair diff and looks for
regressions introduced by that diff. Broaden review only when the change invalidates an earlier
conclusion. Keep nonblocking craft suggestions for the final review rather than reopening settled
work. A blocked task holds its dependents; independent tasks may still finish.

## Resume

At a useful boundary in a long run, follow
[context-management.md](../../docs/context-management.md): prepare a compact task-local handoff and
resume prompt with `/sup-handoff`, and say when a fresh session would help. Preserve the original
requirements, completed evidence, remaining work and ownership. A ready handoff does not stop
approved execution; the owner chooses whether to switch.

On resume read this task's record, remaining requirements and the actual file and runner state.
Preserve completed work and earlier approval; repeat a check only when new evidence or changed
state requires it.
