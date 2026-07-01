---
name: sup-design-review
description: "Use when the user wants a deep multi-perspective review of an existing feature/design doc (a path or a docs/tasks/ name), producing a unified verdict with mandatory changes. For designing a new feature use /sup-design-feature; for bug investigation use /sup-diagnose."
argument-hint: "[path to feature doc, or feature name in docs/tasks/]"
allowed-tools: Read, Grep, Glob, Bash, Agent
---

When invoked as `/sup-design-review [feature-doc-or-name]`:

This is the **clarify + critic + review** phase of the gated pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md). It hosts the two
clean-context adversaries the flow's question engine depends on, plus the specialist panel:

- a **clarifier** (ambiguity sweep): where would the user, re-reading cold in three months, build something different? Close-or-defer every finding, zero dangling.
- a **coherence critic** (over the **edits-log** — the Approve/Edit/Drop/Save-as-OQ record a Socratic design pass produced). It includes an always-on-invariant linter. Run it ONLY when an edits-log exists (a design built by `/sup-design-feature` / `/sup-improve`); skip it for a hand-written doc with no log.
- the **specialist panel** — the domain reviewers, synthesized as a **two-stage reviewer gate** (Phase 4): Stage 1 traces every design behavior to code + a test assertion; Stage 2 = the always-on invariants + the perf budget.

Both adversaries run in CLEAN context and Read their inputs themselves (no paraphrase poisoning); the
controller inlines nothing. If your project defines dedicated clarifier/critic agents, dispatch those;
otherwise use `general-purpose` agents with the mandates below.

## Phase 1: Locate and Read the Design Document

Find the feature doc:
1. If a full path is given, read it directly
2. If a feature name: check `docs/tasks/[name]/design.md`
3. If not found: ask the user for the path

Read the full document content — you'll write it into the shared brief file (Phase 2), not paste it into each subagent.

## Phase 2: Gather Context Bundle (write it to a FILE, once)

Follow the file-handoff + ledger discipline: do NOT paste this brief into all prompts — write it ONCE
and pass the path.

Before dispatching reviewers, assemble the context bundle they'll all share:
- Read classes/files referenced in the design doc
- Read the project's critical-patterns / gotchas doc and context anchor
- Check the relevant domain index for related system docs
- Identify which existing systems are being modified vs. created new

Write a `brief.md` to a scratch dir for this review
(`<scratch>/design-review-<slug>/brief.md`), under ~2000 words, containing:
- The full design doc text (path; the clean-context agents Read the real `design.md`, don't rely on the brief copy)
- Key existing code patterns (cited as `file:line`)
- Relevant critical-pattern gotchas + the always-on invariants this design touches
- List of systems being modified

**The edits-log.** If the design was produced by a Socratic pass (`/sup-design-feature` / `/sup-improve`),
locate its edits-log (the Edit/Drop/Save-as-OQ record) and write it to
`<scratch>/design-review-<slug>/edits-log.md`; the coherence critic consumes it. If there is no
edits-log (a hand-written doc), skip the critic — its checks have no input.

Then write the ledger `progress.md` next to it, listing the reviewers as PENDING: the specialists +
the clarifier, plus the critic iff an edits-log exists. Mark each DONE only once its report file
exists; on a resume after a crash, re-dispatch ONLY the still-PENDING reviewers.

## Phase 3: Dispatch Parallel Subagent Reviews

Launch ALL reviewers **in a single message** (this makes them run in parallel). Each subagent gets
the brief PATH from Phase 2 (not the pasted text) plus its specific mandate, and is told to WRITE its
full review to `<scratch>/design-review-<slug>/report-<role>.md` and RETURN only a 3-line summary +
that path. The two clean-context agents Read the real `design.md` (+ the edits-log) themselves; pass
them the PATHS, not the brief copy. Update `progress.md` as each report appears.

**IMPORTANT:** Use a single message with all Agent tool calls. Do NOT launch them sequentially.

Select reviewers based on the design's concerns. A typical panel (customize the specialists for your
project's domains):

### Agent 1: Software Architect (`software-architect`, mandatory)
```
YOUR REVIEW MANDATE — Software Architecture:
- SRP: Does each new class/module have a single, well-defined responsibility?
- Coupling: Tight coupling between systems that should be independent? Dependency direction?
- Interface contracts: Are APIs clean? Could implementation change without breaking consumers?
- Extensibility: If requirements change, how much code needs to change?
- SOLID violations: check each principle, especially DIP and OCP.
- Existing patterns: does it follow or deviate from project patterns? Deviations need justification.
- Naming: do names accurately describe purpose?

OUTPUT FORMAT:
## Architecture Review
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Score: [1-5] — [1-line rationale]
Target ~500 words; expand to ~1000 for large features. Cite classes and files.
```

### Agent 2: QA / Testability (a test/QA specialist)
```
YOUR REVIEW MANDATE — Testability & Quality Assurance:
- Test plan completeness: all code paths covered? Happy path AND failure paths?
- Edge cases: empty state, duplicates, wrong values, boundary conditions?
- Regression risk: what existing functionality could break?
- Error handling: failures graceful (log + fallback) or silent?
- Environment differences: dev vs staging vs prod behavior?
- Race conditions: timing dependencies? Initialization order?

OUTPUT FORMAT:
## QA & Testability Review
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Suggested Tests
- [test description] — [unit or integration]
### Score: [1-5] — [1-line rationale]
```

### Agent 3: Right-Sizer (scope advisor — `software-architect`, second brief)
```
YOUR REVIEW MANDATE — Right-Sizing (flag BOTH directions, never just cut):
Find where the design is the WRONG size — too big OR too small — and hand the user OPTIONS, not verdicts.
Over-built? ROI vs user-facing improvement; a 20%-effort/80%-value slice; a piece that could DEFER
  (with a concrete trigger to revisit) rather than be built now; YAGNI.
Under-built? Will a too-thin first cut force an expensive rework later? Is a deferred piece missing a
  re-activation trigger? Does the MVP omit something whose absence makes the feature unusable?
Both: risk/reward + blast radius; debt created vs paid down; dependencies; rollback ease.
Phrase every scope finding as an OPTION (defer-with-trigger / simplify / grow / keep). Do NOT recommend
deleting work outright — recommend deferring with a trigger. You are ONE advisory voice; the user decides.

OUTPUT FORMAT:
## Right-Sizer Review
### Scope options for the user (each is a CHOICE, not a mandate)
- [DEFER(+trigger)/SIMPLIFY/GROW/KEEP] — [item] — [what changes] — [gained / lost]
### Score: [1-5] — [is this the right size, too big, or too small?]
Keep under 400 words.
```

### Agent 4: Domain specialist(s)
Add one reviewer per system the design touches (a project-specific specialist agent, or a
`general-purpose` agent with a mandate scoped to that domain: perf/security/data/etc.).

### Agent 5: Clarify sweep (clean context, ambiguity-hunt mode)
```
Ambiguity hunt over a written design.md.
Slug: <slug>
Read these YOURSELF (inline nothing is trusted):
- docs/tasks/<slug>/design.md   (the design to attack)
- <the relevant domain index>    (for the canonical terms/contracts)
Run the ambiguity classes + the invariant lens per .claude/docs/ambiguity-checks.md. Answer: where would
the user, re-reading cold in three months, reasonably build something different than intended now? Cite
the design line on every finding. Surface, do not resolve. Write your full bullet list to
<scratch>/design-review-<slug>/report-clarifier.md and return a 3-line summary + that path.
```

### Agent 6: Coherence critic — ONLY if an edits-log exists
```
Coherence pass over a design.md draft + its edits-log.
Read these YOURSELF:
- docs/tasks/<slug>/design.md
- <scratch>/design-review-<slug>/edits-log.md   (the Approve/Edit/Drop/Save-as-OQ record)
Upstream to Read for citations: the relevant domain index + the always-on invariants + governing
.claude/rules/*.md. Look for cross-section drift, coherence damage from user edits, structural gaps, and
always-on-invariant leaks the per-section walk could not see. Cite >=1 draft location AND >=1
upstream/log location per finding. Write to <scratch>/design-review-<slug>/report-critic.md and return
a 3-line summary + path. If no edits-log was provided, skip.
```

## Phase 4: Synthesize Reviews

Once all reviewers return, READ their report files (`report-*.md` in the scratch dir) and
synthesize them into a unified review through the **two-stage reviewer gate**:
- **Stage 1 — behavior coverage.** Trace every user-facing behavior / AC in the design to a concrete code location + a test assertion (at design time: the *planned* Implementation + Verification entry; post-code: the *actual* one). A behavior with no code path or no test is a Stage-1 finding — even if no reviewer named it.
- **Stage 2 — invariants + perf.** The always-on invariants checklist + the perf budget.

Working from the files (not full inline dumps) keeps this controller context lean.

### 4.1: Deduplicate
Multiple reviewers may flag the same issue. Merge duplicates, keep the strongest phrasing.

### 4.2: Cross-Cutting Concerns
Check for contradictions between reviewers (e.g., architect says "add abstraction", right-sizer says "defer it with a trigger"). Resolve by weighing:
- Safety concerns (data integrity, thread safety, resource leaks) always win
- If non-safety: the right-sizer is ADVISORY, not the decider. Do NOT auto-favor either side. Surface the contradiction as a scope OPTION in "Open Questions for the user" (defer-with-trigger vs build-now, with what each costs) and let the user choose. Never present a scope cut as a mandatory change.

### 4.3: Integration Risk Matrix
| System Modified | Risk Level | Flagged By | Mitigation |
|---|---|---|---|

### 4.4: Assumption Register
| # | Assumption | Confidence | Impact if Wrong |
|---|---|---|---|

## Phase 5: Final Verdict

### Scoring Table
| Dimension | Score | Reviewer | Notes |
|---|---|---|---|

### Overall Verdict (one of)
- **APPROVE** — Ship it. Minor suggestions only (non-blocking).
- **APPROVE WITH CHANGES** — Good design, specific issues must be addressed. List mandatory changes.
- **RETHINK** — Core approach sound but significant gaps need design work.
- **REJECT** — Fundamental issues. Explain why, suggest a better direction.

### Mandatory Changes (from all reviewers, deduplicated)
1. **[MUST]** [change] — flagged by [reviewer(s)]

### Recommended Improvements (non-blocking)
1. **[SHOULD]** [improvement]

### Open Questions for the user
Fold the ambiguity-hunter's findings here: each genuine fork or user-only decision phrased as a one-line question the user can answer to unblock. Do not answer them yourself.

### Suggested Next Steps
1. [Concrete action]
2. [Implementation order]
3. [Testing strategy]

## Phase 6: Update Session State

Update `production/session-state/active.md`: feature reviewed, verdict, count of mandatory changes.

## Rules

- **Launch all reviewers in ONE message** (the specialists + clarifier, + critic when an edits-log exists) — this is what makes them parallel. Sequential defeats the purpose.
- **Task-first output.** The per-reviewer `report-*.md` files are ephemeral scratch; the synthesized verdict folds into the design doc. If a standalone review summary is persisted, write it INTO the reviewed feature's folder (`docs/tasks/<name>/review-<YYYY-MM-DD>.md`), never a `docs/reviews/` type folder.
- **File-handoff + ledger** — write the brief once and pass its path; each agent writes its full report to a file and returns a short summary + path; keep `progress.md` so a crash never re-runs a finished reviewer.
- **Be constructive, not adversarial** — the goal is to ship better, not find fault.
- **Every criticism must include a suggested fix** — "this is wrong" without "do this instead" is not actionable.
- **Distinguish blocking from non-blocking** — don't hold up good designs for cosmetic issues.
- **No hallucinated issues** — only flag problems justified by codebase evidence. If uncertain, phrase as a question.
- **Proportional depth** — a 20-line change doesn't need the same scrutiny as a new subsystem.
- **Small-team context** — resolve non-safety abstraction-vs-simplicity ties toward the simpler option that works.
