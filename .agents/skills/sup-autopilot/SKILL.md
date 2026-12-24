---
name: sup-autopilot
description: "Carry a task through design, implementation and verification. Use for explicit AutoPilot or end-to-end execution requests; supports full, semi and manual modes."
argument-hint: "[full|semi|manual] [review=deep] <task, or a path to a brief file>"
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

`review=deep` (opt-in, combines with any mode) reviews the design in rounds until two clean rounds in a
row, at most three; `development-workflow.md` §3 defines a round and the settled, reopen and churn rules.

Announce the mode once. An explicit mode wins; later switches affect remaining work. Honor the
actual request: a plan-only request stops at the plan, and approval already supplied is not
requested again. Silence is not approval. Ask only for missing decisions that affect the result, grouped
in rounds with recommended answers per [ask-style.md](../../docs/ask-style.md); look facts up instead of
asking them.

## Execution

- Establish the deliverable, relevant constraints and evidence of completion. Preserve the owner's
  requirements; only the owner drops one. For substantial work keep the original brief and
  requirement status in the task record (`docs/tasks/<name>/`).
- Read the source needed for this task. Confirm an existing mechanism before promising to use it; new
  mechanisms belong explicitly in the design.
- For a written `design.md`, dispatch a clean-context `design-paraphraser` before approval (in `full`,
  before implementation), compare its paraphrase with the brief yourself and resolve the differences.
  Show the paraphrase at the gate in `semi` and `manual`; record the comparison in `full`.
- Implement directly unless an independent track or review warrants delegation. For delegates use
  the capability-based model selection in `CLAUDE.md`; `crew` is workload intent, not a model pin or
  an obligation to delegate. Keep the owner's main-session selection.
- When an approach fails, change it within scope rather than repeating it, and check that the failure is
  real: a positive control passes and the injected fault took effect.
- Continue through relevant checks and repairs. Point-review foundation and risky units, then review the
  whole delivery once (`development-workflow.md` §7). Use independent review for the risks defined in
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

A short task needs a concise plan and completion evidence. Use a task map for dependencies. When the
`run-dashboard` extra is installed (`extras/run-dashboard.md`), start it for every run, small ones
included; resume the existing run ID unless it is finished or missing.

- Pass `--run <id>` on every update. Use `ask` before an owner question or gate and `answered` on reply.
- Mark stages `active` then `done`, with `--what` on entry and `--did` plus `--checked` on exit, in one or
  two plain sentences in the owner's language. Use `log` for decisions, surprises, repair causes and
  handoffs.
- After repairs and verification run `check`, resolve what it finds, then `finish`. Never report a run
  finished before repairs and required checks finish.
- For a long run `python scripts/measure_run.py <session id>` reports token use by role from the Claude
  Code transcript.

Report what changed, the relevant verification, and the remaining blockers or owner-only
validation. Mark owner-only checks `owner-deferred`. End the task record with its Settled, Not done and
Known bugs lists (`development-workflow.md` §8). Commit only this task's paths when committing is
part of the authorized workflow; publishing stays a separate boundary. If tooling or workflow
friction cost retries, file one short report in `docs/feedback/`.

## Repair handoffs

When a delegated phase returns a blocking finding, send the original author the verbatim blocking lines,
the failed acceptance condition and the evidence. Ask for the cause in one sentence before the fix, then an
updated file and verification report. A weakened or deleted assertion does not resolve the finding.

Keep an ordinary repair in the author's existing context. If that context is stuck or lacks the
required information, hand off with the failure evidence and a changed approach; repeating the same
request is not progress. Record the handoff in the task map.

The independent reviewer rechecks the named findings against the repair diff and looks for
regressions introduced by that diff, at most twice per unit. A repeated bypass of the same condition stays
unresolved and goes to the report. Broaden review only when the change invalidates an earlier
conclusion. Keep nonblocking craft suggestions for the final review rather than reopening settled
work. A blocked task holds its dependents; independent tasks may still finish.

## Resume

At a useful boundary in a long run, follow
[context-management.md](../../docs/context-management.md): prepare a compact task-local handoff and
resume prompt with `/sup-handoff`, and say when a fresh session would help. Preserve the original
requirements, completed evidence, remaining work and ownership. A ready handoff does not stop
approved execution; the owner chooses whether to switch.

On resume read this task's record, remaining requirements and the actual file and runner state. Its
Settled list is not reopened; its Not done items are offered to the owner once, never taken on silently.
Preserve completed work and earlier approval; repeat a check only when new evidence or changed
state requires it.
