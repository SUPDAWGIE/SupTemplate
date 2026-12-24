---
name: sup-design-review
description: "Use when the user wants an independent deep review of an existing feature/design doc (a path or a docs/tasks/ name), producing a unified verdict with mandatory changes. For designing a new feature use /sup-design-feature; for bug investigation use /sup-diagnose."
argument-hint: "[path to feature doc, or feature name in docs/tasks/]"
allowed-tools: Read, Grep, Glob, Bash, Agent
---

When invoked as `/sup-design-review [feature-doc-or-name]`:

This is the **clarify + critic + review** phase of the pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md). It hosts the two
clean-context adversaries the flow's question engine depends on, plus the specialist reviewers:

- [`design-clarifier`](../../agents/design-clarifier.md) (Mode A), the ambiguity sweep: where would the owner, re-reading cold in three months, build something different? Close-or-defer every finding, zero dangling.
- [`design-critic`](../../agents/design-critic.md) (F1 to F6), the coherence pass over the **edits-log** (the Approve/Edit/Drop/Save-as-OQ record a Socratic design pass produced). F6 is the always-on-invariant linter. Select it for coherence risk ONLY when an edits-log exists (a design built interactively by `/sup-design-feature` / `/sup-improve`); skip it for a hand-written doc with no log.
- [`design-paraphraser`](../../agents/design-paraphraser.md), the comprehension check: a fresh reader restates what the design proposes and how the existing system works. You compare that with the owner's brief; a mismatch is a finding.
- the **specialist reviewers**, synthesized as a **two-stage reviewer gate** (Phase 4): Stage 1 traces each relevant behavior to an implementation contract and a suitable verification method; Stage 2 = the always-on invariants + the perf budget.

Selected adversaries run in CLEAN context and Read their inputs themselves (no paraphrase poisoning);
the controller inlines nothing. If the project replaced these agents, dispatch its own; otherwise use
`general-purpose` agents with the mandates below.

## Phase 1: Locate and Read the Design Document

Find the feature doc:
1. If a full path is given, read it directly
2. If a feature name: check `docs/tasks/[name]/design.md`
3. If not found: ask the owner for the path

Read the design document; pass its path to reviewers rather than duplicating it.

## Phase 2: Gather the Context Bundle (write it to a FILE, once)

Follow the file-handoff + ledger discipline in
[`.claude/docs/subagent-orchestration.md`](../../docs/subagent-orchestration.md): do NOT paste this
brief into each reviewer prompt; write it ONCE and pass the path.

Before dispatching reviewers, assemble the context bundle they'll share:
- Read the classes/files referenced in the design doc
- Read the rules and system pages relevant to the design
- Use an index or retrieval only when needed to locate missing context
- Identify which existing systems are being modified vs. created new

Write a `brief.md` to a scratch dir for this review (`<scratch>/sup-design-review-<slug>/brief.md`),
under ~2000 words, containing:
- The design doc path (reviewers read the real document, not a duplicate in the brief)
- The `<date>-brief.md` path when the task has one (the original ask, for coverage checks)
- Key existing code patterns (cited as `file:line`)
- The relevant gotchas + the always-on invariants this design touches
- The list of systems being modified

**The edits-log.** Only when a selected reviewer needs it, locate the existing Socratic edits-log
(the Edit/Drop/Save-as-OQ record) and write it to `<scratch>/sup-design-review-<slug>/edits-log.md`;
`design-critic` consumes it. If there is no edits-log (a hand-written doc), skip `design-critic`: its
F-classes have no input.

Then write the ledger `progress.md` next to it, listing the reviewers you actually picked (Phase 3
gate) as PENDING (template in the orchestration doc). Mark each DONE only once its findings are saved;
a reviewer with no usable return after one retry is `NOT RUN`, never clean. On a resume after a crash, re-dispatch ONLY the still-PENDING reviewers.

## Phase 3: Dispatch the Reviews

### Pick the panel FIRST (the delegation gate)

An explicitly requested deep review requires independent review. Select the smallest set that covers
the material risks and open questions; there is no fixed panel beyond the paraphrase check. Read the
design's `systems:` frontmatter (set by `/sup-design-feature` / `/sup-improve`) and its risks, then
pick:

| Reviewer | Runs when |
|---|---|
| Agent 1 `software-architect` | architecture, contract or coupling uncertainty needs review |
| Agent 2 QA / Testability (`test-automation`) | the design touches persisted/serialized state, concurrency, or a behavior whose verification is unclear |
| Agent 3 Right-Sizer | scope or cost tradeoffs are unresolved |
| Agent 4 domain specialist(s) | a system the design touches has a specialist, or the design states a per-request / per-item cost |
| Agent 5 `design-clarifier` | ambiguity or requirement coverage needs review |
| Agent 6 `design-critic` | coherence risk needs review AND an edits-log exists |
| Agent 7 `design-paraphraser` | always (`development-workflow.md` §3), unless this run already has its paraphrase of the current design text |

If `systems:` is absent (a hand-written doc), infer it from the design's own "systems being modified"
section rather than defaulting to every reviewer. Combine related questions in one reviewer when
practical. State the picked panel in ONE line before dispatching ("Panel: architect, right-sizer,
clarifier; no persisted state, no domain specialist needed").

Pick each reviewer's model by capability: a stronger model for ambiguous or high-risk review, a
lower-cost capable one for a bounded checklist pass. Resolve concrete model IDs from the current host;
never pin a model name here.

Launch the picked reviewers **in a single message** (this makes them run in parallel; keep a wave to
about three, per the orchestration doc). Each specialist gets the brief PATH from Phase 2 (not the
pasted text) plus its specific mandate, and RETURNS its findings as text; you save each return to
`<scratch>/sup-design-review-<slug>/<role>-findings.md` and then update `progress.md`. The clean-context
agents Read the real `design.md` (+ the edits-log) themselves; pass them only the PATHS their role
permits, never the conversation or a proposed answer.

`/sup-autopilot review=deep` repeats this review in rounds; the round, settled and churn rules are in
`development-workflow.md` §3.

**IMPORTANT:** Use a single message with all Agent tool calls for a wave. Do NOT launch them one per
message.

### Agent 1: Software Architect (`software-architect`)
```
Read the shared brief at <scratch>/sup-design-review-<slug>/brief.md and the design doc it names.

YOUR REVIEW MANDATE — Software Architecture:
- SRP: Does each new class/module have a single, well-defined responsibility?
- Coupling: Tight coupling between systems that should be independent? Dependency direction?
- Interface contracts: Are APIs clean? Could implementation change without breaking consumers?
  When the design reuses a callable, is its real signature quoted from source?
- Extensibility: If requirements change, how much code needs to change?
- SOLID violations: check each principle, especially DIP and OCP.
- Existing patterns: does it follow or deviate from project patterns? Deviations need justification.
- Naming: do names accurately describe purpose?

OUTPUT FORMAT (return as text):
## Architecture Review
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Score: [1-5] — [1-line rationale]
Target ~500 words; expand to ~1000 for large features. Cite classes and files.
```

### Agent 2: QA / Testability (`test-automation`)
```
Read the shared brief at <scratch>/sup-design-review-<slug>/brief.md and the design doc it names.

YOUR REVIEW MANDATE — Testability & Quality Assurance:
- Verification completeness: does each behavior have a check that can observe it? Happy path AND
  failure paths?
- Edge cases: empty state, duplicates, wrong values, boundary conditions?
- Regression risk: what existing functionality could break?
- Error handling: failures graceful (log + fallback) or silent?
- Environment differences: dev vs staging vs prod, or local vs packaged behavior?
- Race conditions: timing dependencies? Initialization order?
- Persisted state: version bump, compatibility and migration handled?

OUTPUT FORMAT (return as text):
## QA & Testability Review
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Suggested Checks
- [check description] — [unit / integration / runtime / manual]
### Score: [1-5] — [1-line rationale]
```

### Agent 3: Right-Sizer (scope advisor, `software-architect` second brief)
```
Read the shared brief at <scratch>/sup-design-review-<slug>/brief.md and the design doc it names.

YOUR REVIEW MANDATE — Right-Sizing (flag BOTH directions, never just cut):
Find where the design is the WRONG size, too big OR too small, and hand the owner OPTIONS, not
verdicts. Scope is the owner's call.
Over-built? ROI vs user-facing improvement; a 20%-effort/80%-value slice; a piece that could DEFER
  (with a concrete trigger to revisit) rather than be built now; YAGNI.
Under-built? Will a too-thin first cut force an expensive rework later? Is a deferred piece missing a
  re-activation trigger? Does the MVP omit something whose absence makes the feature unusable?
Both: risk/reward + blast radius; debt created vs paid down; dependencies; rollback ease.
Phrase every scope finding as an OPTION (defer-with-trigger / simplify / grow / keep), with what is
gained and lost. Do NOT recommend deleting work outright; recommend deferring with a trigger. You are
ONE advisory voice; the owner decides.

OUTPUT FORMAT (return as text):
## Right-Sizer Review
### Scope options for the owner (each is a CHOICE, not a mandate)
- [DEFER(+trigger)/SIMPLIFY/GROW/KEEP] — [item] — [what changes] — [gained / lost]
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Score: [1-5] — [is this the right size, too big, or too small?]
Keep under 400 words.
```

### Agent 4: Domain specialist(s)
One reviewer per system the design touches that carries a real risk: a project specialist agent (see
`.claude/agents/_index.md`), or a `general-purpose` agent with a mandate scoped to that domain
(perf / security / data / etc.). Same output contract: findings as text, saved by you.

### Agent 5: Clarify sweep (`design-clarifier`, clean context, Mode A)
```
Mode A — ambiguity hunt over a written design.md.
Slug: <slug>
Read these YOURSELF (inline nothing is trusted):
- docs/tasks/<slug>/design.md      (the design to attack)
- <the relevant domain page>        (for the canonical terms/contracts)
- docs/tasks/<slug>/<date>-brief.md (when it exists: read it FIRST, list what it asks for, then
                                     report where the design's requirements manifest disagrees)
Run the ambiguity classes + the invariant lens per your agent definition and
.claude/docs/ambiguity-checks.md. Answer: where would the owner, re-reading this cold in three
months, reasonably build something different than intended now? Cite the design line on every
finding. Surface, do not resolve. Return the bullet list as text.
```

### Agent 6: Coherence critic (`design-critic`, F1 to F6), ONLY if an edits-log exists
```
Coherence pass over a design.md draft + its edits-log.
Read these YOURSELF:
- docs/tasks/<slug>/design.md
- <scratch>/sup-design-review-<slug>/edits-log.md   (the Approve/Edit/Drop/Save-as-OQ record)
Upstream to Read for citations: the relevant domain page + CLAUDE.md + .claude/critical-rules.txt +
the governing .claude/rules/*.md.
Run F1 to F6 per your agent definition (F6 = the always-on-invariant linter). Priority
F4 > F1 > F3 > F2 > F6 > F5. Cite >=1 draft location AND >=1 upstream/log location per finding.
Return the findings as text.
If no edits-log was provided, this agent should not have been dispatched; skip it.
```

### Agent 7: Paraphrase check (`design-paraphraser`, clean context)
```
Design: docs/tasks/<slug>/design.md
```
Pass the design path alone. Do not name the brief, the review or what you expect. Preserve the paraphrase
in full, compare it with the original owner brief yourself (or with the design's stated goal when there
is no brief; say so), and record each mismatch as a finding.

## Phase 4: Synthesize Reviews

Once the reviewers return, READ their saved findings (`*-findings.md` in the scratch dir) and synthesize
them into a unified review through the **two-stage reviewer gate**:
- **Stage 1 — behavior coverage.** Trace each relevant behavior and acceptance criterion to its
  implementation contract and a suitable verification method (at design time: the *planned*
  Implementation + Verification entry; after implementation: the *observed* one). A required behavior
  with no implementation path or no way to verify it is a Stage-1 finding, even if no reviewer named
  it. An automated test is the usual evidence but not the only valid one; a runtime check or a
  documented owner-only check can be.
- **Stage 2 — invariants + perf.** The always-on invariants (`.claude/critical-rules.txt`, the
  governing rules) + the perf budget. A budget number the design cites without a measurement is an
  estimate; the design must plan a measurement on the real target rather than cite it as proof.

Working from the files (not full inline dumps) keeps this controller context lean.

### 4.1: Deduplicate and sort
Multiple reviewers may flag the same issue. Merge duplicates, keep the strongest phrasing. A reviewer
recorded `NOT RUN` is named in the verdict, and its dimension is not reported as clean.

When the author of the design runs this synthesis, sort each finding as fix, contest, escalate or
decline with the rules in `development-workflow.md` §3. An escalated finding goes to "Open Questions for
the owner".

### 4.2: Cross-Cutting Concerns
Check for contradictions between reviewers (e.g., architect says "add abstraction", right-sizer says
"defer it with a trigger"). Resolve by weighing:
- Safety concerns (data integrity, thread safety, resource leaks) always win
- If non-safety: the right-sizer is ADVISORY, not the decider. Do NOT auto-favor either side. Surface
  the contradiction as a scope OPTION in "Open Questions for the owner" (defer-with-trigger vs
  build-now, with what each costs) and let the owner choose. Never present a scope cut as a mandatory
  change.

### 4.3: Integration Risk Matrix
| System Modified | Risk Level | Flagged By | Mitigation |
|---|---|---|---|

### 4.4: Assumption Register
| # | Assumption | Confidence | Impact if Wrong |
|---|---|---|---|

## Phase 5: Final Verdict

Match the verdict's length to the design: cover the substance and drop any section that would come
out empty or one row, saying so in a single line instead of filling it. Do not restate the design;
the owner has already read it.

### Scoring Table
| Dimension | Score | Reviewer | Notes |
|---|---|---|---|

(One row per reviewer actually dispatched. Ambiguity and Coherence rows carry finding counts, not
scores.)

### Overall Verdict (one of)
- **APPROVE** — Ship it. Minor suggestions only (non-blocking).
- **APPROVE WITH CHANGES** — Good design, specific issues must be addressed. List mandatory changes.
- **RETHINK** — Core approach sound but significant gaps need design work.
- **REJECT** — Fundamental issues. Explain why, suggest a better direction.

### Mandatory Changes (from all reviewers, deduplicated)
1. **[MUST]** [change] — flagged by [reviewer(s)]

### Recommended Improvements (non-blocking)
1. **[SHOULD]** [improvement]
2. **[COULD]** [nice-to-have]

### Open Questions for the owner
Fold the clarifier's findings here: each genuine fork or owner-only decision phrased as a one-line
question the owner can answer to unblock. Do not answer them yourself.

### Suggested Next Steps
1. [Concrete action, e.g. "Address mandatory changes, re-review architecture only"]
2. [Implementation order]
3. [Verification strategy]

## Phase 6: Update the task record

Record in the task record: feature reviewed, verdict, count of mandatory changes. Update
`production/session-state/active.md` only when it belongs to this task; never overwrite a sibling
task's anchor.

## Rules

- **Pick, then launch the wave in ONE message.** The Phase 3 gate decides who; sequential dispatch of
  a wave defeats the parallelism.
- **Task-first output.** The per-reviewer `*-findings.md` files are ephemeral scratch; the synthesized
  verdict folds into the design doc. If a standalone review summary is persisted, write it INTO the
  reviewed feature's folder (`docs/tasks/<name>/review-<YYYY-MM-DD>.md`), never a `docs/reviews/`
  type folder (see `docs/README.md`).
- **File-handoff + ledger**: write the brief once and pass its path; reviewers return findings as text
  and you save each one; keep `progress.md` so a crash never re-runs a finished reviewer.
- **Be constructive, not adversarial**: the goal is to ship better, not to find fault.
- **Every criticism must include a suggested fix**: "this is wrong" without "do this instead" is not
  actionable.
- **Distinguish blocking from non-blocking**: don't hold up good designs for cosmetic issues.
- **Report with evidence, then filter.** Surface every issue a reviewer finds, including ones it is
  only moderately confident about, citing the evidence it has (`file:line`, the design line, the
  invariant) and tagging a low-confidence one `[needs-check]`. Never invent an issue without
  evidence. The filtering happens in the MUST/SHOULD/COULD grading and the 4.1 dedup, never by
  staying quiet.
- **Proportional depth**: a 20-line change doesn't need the same scrutiny as a new subsystem.
- **Small-team context**: resolve non-safety abstraction-vs-simplicity ties toward the simpler option
  that works.
