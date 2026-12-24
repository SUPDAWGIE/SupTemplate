---
name: sup-design-feature
description: "Use when the user wants a brand-new (greenfield) feature designed as a ready-to-implement doc in docs/tasks/. For reworking an EXISTING system use /sup-improve; for reviewing an existing design use /sup-design-review; for bugs use /sup-diagnose; if unsure, /sup-spec routes."
argument-hint: "[feature name or description] [--depth easy|medium|hard]"
allowed-tools: Read, Grep, Glob, Bash, Write, Edit, Agent
---

When invoked as `/sup-design-feature [feature]`:

The design spine. Capture the ask, resolve the material unknowns and review the risks; use the
interactive question engine only when an interview is requested or a decision genuinely needs one.
It produces ONE document, `docs/tasks/[name]/design.md`, containing the design AND its folded review
findings, ready to implement. A plan-only request or semi mode stops for design approval. Existing
implementation authorization persists; do not ask for it again.

This skill is one phase of the pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md). It reads the question
engine from `.claude/docs/` (do not re-implement it):
[`ask-style.md`](../../docs/ask-style.md) (how every question is worded),
[`socratic-loop.md`](../../docs/socratic-loop.md) (the 4-state per-section walk + edits-log),
[`interview-depth.md`](../../docs/interview-depth.md) (the easy/medium/hard dial),
[`ambiguity-checks.md`](../../docs/ambiguity-checks.md) (the probing frames + ambiguity classes).

**Dashboard (when the `run-dashboard` extra is installed):** unless the whole answer fits in one reply,
start a run with `--flow feature` and move its stages as the phases below begin and end
(`development-workflow.md` §5).

## Phase 1: Capture + read context

1. Capture the feature ask **verbatim** as the immutable baseline (the documented anti-pattern is
   reconstructing the idea from a guess; the capture must actually happen). Determine the kebab
   folder name (e.g. "dev settings panel" -> `dev-settings`).
   For substantial work, preserve it in `docs/tasks/<name>/<YYYY-MM-DD>-brief.md`, unedited, with
   later thoughts under dated additions. A small bounded task can use a concise requirement
   checklist instead; the brief/manifest references below then refer to that checklist. Do not
   force extra artifacts on small work.
   **If the ask was dictated**, write one transcription-glossary line BESIDE the verbatim text (never
   a correction inside it) mapping each speech-to-text artifact to the term it meant (e.g. `"cash"` =
   cache).
2. Read the relevant system pages and the source files the feature will touch; use an index or
   retrieval only when needed to locate them. Check `docs/tasks/` for adjacent in-progress work, and
   the `.claude/rules/*.md` governing this area.
3. **Goal:** don't design in a vacuum. Know what exists, and ground every later question in a real
   loaded constraint (a perf budget, an existing API contract, a duplicate module).

## Phase 2: Resolve size + depth

Per `interview-depth.md`, resolve the **interview depth** (easy/medium/hard, default medium); per the
workflow doc resolve **`size:`** (XS/S/M/L). Infer size from scope, dependencies and risk, and honor
an explicit depth. Ask only when a material preference is unclear, then as ONE combined
`AskUserQuestion` (ceremony size + probe depth) phrased per `ask-style.md`, since the owner treats
them as one instinct. State what each picks (e.g. "S + medium: a 4-section doc, I walk the real
decisions with you"). If `--depth=` was passed, take it silently; do not ask a ceremonial size
question. Record `size:` in frontmatter.

## Phase 3: Write and review the design

Create `docs/tasks/[name]/design.md` (lowercase-kebab folder; frontmatter `type: feature`,
`status: design`, `size: XS|S|M|L`, `crew: light|standard|heavy` (the workload intent for delegated
work, not a pinned model or an agent count, per `CLAUDE.md`; state it only when it is not the default
`standard`), `systems: [...]`, `created`, `updated`, `tags`). Write coherent chunks suited to the
document's size; a skeleton and section-by-section writes are optional (useful for a long doc, per
[`context-management.md`](../../docs/context-management.md)). The 6-section `design.md` (the size
dial decides which get real content vs a one-liner):

```markdown
# Feature: [Name]

> Idea (verbatim): "[the owner's one-liner, unedited]"
> Ask of record: `<YYYY-MM-DD>-brief.md`

## 0. Requirements manifest

[The ask, split into the smallest units that can independently be true or false about the finished
 feature, each row carrying THE OWNER'S EXACT WORDS. Everything counts: the idea, the asides, the
 constraints, the stack preference, the "and it'd be nice if". A paraphrased requirement drifts
 exactly like a paraphrased ask, which is why this table holds quotes, not summaries.]

| ID | From the ask (verbatim) | Status | Basis | Where |
|----|-------------------------|--------|-------|-------|
| R01 | "the panel opens from the settings menu" | in-design | — | §1 AC-2 |
| R02 | "and it remembers the last tab" | in-task | — | §1 AC-4 → T03 |
| R03 | "make it match the dashboard style" | deferred | no styling pass at this size | ship report |
| R04i | *(implied)* something has to close it | in-design | raised in the interview | §1 AC-3 |

Statuses: `open` · `in-design` · `in-task` · `done` · `placeholder` · `deferred` · `dropped`.

## 1. Intent + goals
[The user-facing problem. Top 3 quality goals: a perf-budget cost, the invariants it respects, the
 user-facing goal. User-observable acceptance scenarios in Given/When/Then, business/feel language
 only, NO class/module/config names. Coverage floor: every behavior carries >=1 AC, covering
 happy / failure-edge / perf-budget / invariant / data-versioning where they apply. A numerical AC
 names its subject, measurement window and statistic, and has a feasible baseline.]

## 2. Constraints
[The perf budget (a number + how it's measured), the always-on invariants this touches, system
 conventions, backward-compat with data/consumers. Gate checks live here.]

## 3. System interaction
[A flowchart: the actors and the subsystems they touch + the contracts between them (APIs,
 config refs, interfaces). Declare every node before any edge; confirm in prose, never raw diagram.]

## 4. Solution strategy + decisions
[The approach in 2-3 sentences. Inline `## Decision: <title>` blocks where the blast-radius gate fires
 (see Phase 5). Reuse-not-reinvent: name the existing pattern/class/module you extend, and when what
 you reuse is CALLABLE, QUOTE ITS SIGNATURE from source with the `file:line` you read it at, never
 from its name, docstring or semantics. A reuse check that reads only the semantics produces a
 citation without a contract (the call site then passes the wrong arguments or parses a return shape
 that never existed); a verification that stops one question short is more dangerous than none,
 because it leaves a citation behind.]

## 5. Runtime flow            <!-- M+ ; S a sentence ; XS N/A -->
[A sequence over the systems for each critical flow; alt/else branches = failure modes;
 perf-budget notes. Confirm in prose.]

## 6. Risks + open questions
[Perf-debt, the sharpest clean-context failure vector, and the Open-Questions table
 (- [ ] <q>? Default now: <X>. Lands in: <dest>. Resolve by: <stage trigger or date>.)]

## Contract                   <!-- only when the surface changes; see Phase 6 -->
## Implementation             <!-- the class/module/config mapping the ACs must NOT name -->
```

For an explicitly interactive design or a deep interview, walk the unanswered material decisions with
the Socratic 4-state machine (`socratic-loop.md`): number a section's decisions, one
`AskUserQuestion` per decision (Approve / Edit / Save-as-OQ / Drop), and keep the edits-log. Reuse
decisions the owner already supplied or approved. In full or previously authorized runs, decide
reversible details yourself and report them as assumptions; ask only for missing input that blocks a
sound decision. Batch-veto and per-section approval are tools, not automatic gates.

### Manifest rules (section 0)

- **Only the owner sets `dropped`, and only with a quote of them saying so** in the Basis column. You
  may PROPOSE dropping something; that is an interview question, not a status change. **Silence never
  cancels anything**: a requirement the owner stopped mentioning is still live, and forgetting must not
  look like deciding.
- **`deferred` is not `dropped`.** Postponing is yours to decide, cancelling is not. Every `deferred`
  row is named in the ship report, so the owner learns about it while the work is fresh.
- **Implicit requirements get a trailing `i`** (`R04i`): what the ask clearly implies but never says
  ("a settings panel" implies a way to close it). These are the most dangerous rows: too obvious to
  state, too big to skip. Route them into the interview rather than inventing or ignoring them.
- **One requirement = one thing that can independently be true or false.** "opens from the menu and
  remembers the last tab" is TWO rows; one can work while the other does not. A long ask yielding
  three rows means you summarised instead of atomising.
- **Constraints are not requirements.** Keep a constraint (a budget, a compatibility promise) in
  section 2 unless it represents new work.
- **Update the rows, never rewrite the table**, and only at the transitions that change one: after the
  clarify sweep, after the task map, after each implemented task, at ship.

### Design rules
- **Follow existing project patterns**: check how similar things are done and name the pattern/class
  you extend. Use real names in the Implementation section, never in an AC.
- **User language in ACs, code names in Implementation.** Write "when the balance hits zero the action
  stops", not "`AutoAction` checks `balance<=0`". The forbidden-token rule (`ambiguity-checks.md`)
  keeps the two layers separate.
- **Numbers carry provenance.** Every budget, cost or count in the doc says whether it was measured
  (by what, when), inherited (from where) or inferred. Never present an estimate as a measurement.
- **The smallest design that hits the goals.** Don't spec aspirational features with no backing system.

## Phase 4: Paraphrase check, then a clarify sweep when the risk warrants it

**Always:** dispatch [`design-paraphraser`](../../agents/design-paraphraser.md) with the `design.md` path
alone. Compare its paraphrase with the brief yourself; a mismatch or a section it cannot restate is a
finding to fix before the owner sees the design. Show the paraphrase at the approval stop. Sort findings
as fix, contest, escalate or decline (`development-workflow.md` §3).

Independent review is required for high-risk changes (persisted state, concurrency, cross-system
contracts), program-sized designs and explicit deep-review requests. For other designs, review
locally unless an independent pass would resolve a concrete uncertainty.

When requirement ambiguity is the question, dispatch the
[`design-clarifier`](../../agents/design-clarifier.md) agent in **Mode A** over the written doc (it
Reads the `design.md` itself; inline nothing, no paraphrase poisoning). Pass the slug + the
`design.md` path + the relevant domain page. Close-or-defer every finding it returns, zero dangling
(resolve in place, or an Open-Questions row with where-it-lands + resolve-by).

**Also pass the `<date>-brief.md` path, and give the sweep a coverage half:** read the brief FIRST and
build its own list of what the brief asks for, THEN read section 0 and report where the two disagree:
anything in the ask the design covers nowhere, and anything section 0 claims that the sections do not
deliver. Order matters: the manifest is our claim about the ask, not evidence about it, and a reader
who starts from our list can only confirm it. For a bounded low-risk design, the author can run this
coverage check directly. At `hard`, also run the Mode-B failure-mode pass and fold the sharpest
vector into Risks.

**Depth `hard` / large feature:** instead of the inline sweep, delegate the whole review to
`/sup-design-review <doc path>` (which selects independent reviewers for the material risks), then
fold its mandatory changes back in.

## Phase 5: The blast-radius ADR gate

For each Approved decision in Section 4, apply the blast-radius 2-of-3 test: **irreversible** (>=3 days
to redo, e.g. a persisted-data version bump, a public schema, an API contract once consumers reference
it) / **multi-module contract** / **a legitimate non-strawman alternative existed**. 2-of-3 fires ->
write an inline `## Decision: <imperative-title>` block (Drivers cite the perf budget / an invariant /
a roadmap goal; >=2 considered options no strawman; Chosen + why; Consequences with real negatives like
"costs ~0.3ms per request" or "adds a migration requirement"). Expect **0 to 2** per feature, NOT 5
to 12. Don't invent drivers to manufacture a decision. Graduate to a separate ADR only for an L-sized
cross-domain decision that outlives the task (use `/sup-architecture-decision`).

## Phase 6: Contract section (when the surface changes)

Add a `## Contract` section ONLY if the feature changes a surface (skip-when-N/A): new public
function/API signatures, configuration keys, a persisted-data schema or file-format change, or a
data-version-bump plan with its compatibility and migration handling (staged in this folder, never a
live bump now; the live bump is a separate authorization). The surface is **derived** from the
design's behaviors, not invented field-by-field. Set `systems: [...]` frontmatter, which routes the
implement phase to the right scaffold + specialist. The "does this touch stored/serialized state?"
question gates whether the version-bump plan is needed.

## Phase 7: Fold the review + register

1. The doc must read as a clean, correct design, not a design with a patch layer. Apply every clarify
   finding directly; append a short `## Review log ([date])` audit trail (each finding + its
   resolution), not a separate review file. Set the frontmatter `status` and add a one-line verdict.
   **Make section 0 traceable before presenting:** resolve each row or mark it explicitly `open` with
   its impact and the owner decision it needs. Present such questions in the proposal and stop before
   dependent implementation. `deferred` rows carry their reason; `dropped` rows carry the owner's quote.
2. Register: add the feature under a roadmap **## Now** section when the project keeps one (portfolio
   altitude; don't duplicate the design there), and update the task record. Update
   `production/session-state/active.md` only when it belongs to this task; never overwrite a sibling
   task's anchor.
3. Present to the owner: the feature in 2-3 lines, the doc link, the size, and the Open Questions for
   them to answer. For plan-only or semi mode, **STOP** for design approval. Otherwise continue only
   within existing implementation authorization (the implement phase: scaffold + specialist, relevant
   checks, the always-on invariants).

## Rules
- **One doc, not two**: design + folded review in the same file (the `## Review log` is an audit
  trail, not a diff).
- **Capture the supplied ask verbatim.** Do not ask the owner to dictate it again; interview only
  unanswered material decisions, or when an interview was explicitly requested.
- **Fix, don't annotate**: if the clarify sweep finds a gap, fix the design; don't leave "TODO: fix this".
- **Codebase over docs**: if the doc says one thing and the code says another, trust the code; read
  the source if uncertain.
- **User language in ACs**: the class/module/config mapping lives in `## Implementation`, never in an
  acceptance criterion.
- **Open questions are for the owner**: pause for scope / priority / UX answers rather than guessing.
- **Honor active authorization.** Plan-only and semi runs stop for approval; full or previously
  authorized implementation proceeds once the required decisions are resolved.
