---
name: sup-design-feature
description: "Use when the user wants a brand-new (greenfield) feature designed and written up as a ready-to-implement doc in docs/tasks/. For improving/reworking an EXISTING feature use /sup-improve; for a heavier clean-context clarify+critic pass use /sup-design-review; for bugs use /sup-diagnose; if unsure which path, /sup-spec routes you."
argument-hint: "[feature name or description] [--depth easy|medium|hard]"
allowed-tools: Read, Grep, Glob, Bash, Write, Edit, Agent
---

When invoked as `/sup-design-feature [feature]`:

The design spine. It runs the question-heavy front (capture -> interview -> socratic walk ->
clarify sweep) and produces ONE document, `docs/tasks/[name]/design.md`, that contains the design AND
its folded review findings, ready to implement. It STOPS for your approval; nothing is implemented.

This skill is one phase of the gated pipeline in
[`.claude/docs/development-workflow.md`](../../docs/development-workflow.md). It reads the question
engine from `.claude/docs/` (do not re-implement it):
[`ask-style.md`](../../docs/ask-style.md) (how every question is worded),
[`socratic-loop.md`](../../docs/socratic-loop.md) (the 4-state per-section walk + edits-log),
[`interview-depth.md`](../../docs/interview-depth.md) (the easy/medium/hard dial),
[`ambiguity-checks.md`](../../docs/ambiguity-checks.md) (the probing frames + ambiguity classes).

## Phase 1: Capture + read context

1. Capture the feature ask **verbatim** as the immutable baseline (the documented anti-pattern is reconstructing the idea from a guess; the capture must actually happen). Determine the kebab folder name (e.g. "dev settings panel" -> `dev-settings`).
2. Read the project context anchor + the relevant domain index / module docs + the source files the feature will touch (the read-context-then-interview rule). Check `docs/tasks/` for adjacent in-progress work, and `.claude/rules/*.md` for the gotchas governing this area.
3. **Goal:** don't design in a vacuum. Know what exists, and ground every later question in a real loaded constraint (a perf budget, an existing API contract, a duplicate module).

## Phase 2: Resolve size + depth (the two knobs, one opening question)

Per `interview-depth.md`, resolve the **interview depth** (easy/medium/hard, default medium); per the
workflow doc resolve **`size:`** (XS/S/M/L). Ask these as ONE combined opening `AskUserQuestion`
(ceremony size + probe depth), phrased per `ask-style.md`, since the user treats them as one instinct.
State what each picks (e.g. "S + medium: a 4-section doc, I walk the real decisions with you"). If
`--depth=` was passed, take depth silently and ask only size. Record `size:` in frontmatter.

## Phase 3: Write the design.md skeleton, then walk it section by section

Create `docs/tasks/[name]/design.md` (lowercase-kebab folder; frontmatter `type: feature`,
`status: design`, `size: XS|S|M|L`, `systems: [...]`, `created`, `updated`, `tags`). Write
the skeleton headers first, then fill + walk one section at a time per
[`context-management.md`](../../docs/context-management.md) (keeps the context window holding only the
current section). The 6-section `design.md` (the size dial decides which get real content vs a
one-liner):

```markdown
# Feature: [Name]

> Idea (verbatim): "[the user's one-liner, unedited]"

## 1. Intent + goals
[The user-facing problem. Top 3 quality goals: a perf-budget cost, the invariants it respects, the
 user-facing goal. User-observable acceptance scenarios in Given/When/Then, business/feel language
 only, NO class/module/config names. Coverage floor: every behavior carries >=1 AC, covering
 happy / failure-edge / perf-budget / invariant / data-versioning where they apply.]

## 2. Constraints
[The perf budget (a number + how it's measured), the always-on invariants this touches, system
 conventions, backward-compat with data/consumers. Gate checks live here.]

## 3. System interaction
[A flowchart: the actors and the subsystems they touch + the contracts between them (APIs,
 config refs, interfaces). Declare every node before any edge; confirm in prose, never raw diagram.]

## 4. Solution strategy + decisions
[The approach in 2-3 sentences. Inline `## Decision: <title>` blocks where the blast-radius gate fires
 (see Phase 5). Reuse-not-reinvent: name the existing pattern/class/module you extend.]

## 5. Runtime flow            <!-- M+ ; S a sentence ; XS N/A -->
[A sequence over the systems for each critical flow; alt/else branches = failure modes;
 perf-budget notes. Confirm in prose.]

## 6. Risks + open questions
[Perf-debt, the sharpest clean-context failure vector, and the Open-Questions table
 (- [ ] <q>? Default now: <X>. Lands in: <dest>. Resolve by: <stage trigger or date>.)]

## Contract                   <!-- only when the surface changes; see Phase 6 -->
## Implementation             <!-- the class/module/config mapping the ACs must NOT name -->
```

**Walk each section with the Socratic 4-state machine** (`socratic-loop.md`): render the whole section,
number its decisions, then one `AskUserQuestion` per decision (Approve / Edit / Save-as-OQ / Drop), keep
the edits-log, write the section to disk at section end. Volume scales with depth + size. At `easy`,
decide the reversible calls yourself and surface an assumptions ledger for one batch-veto.

### Design rules
- **Follow existing project patterns** — check how similar things are done and name the pattern/class you extend. Use real names in the Implementation section, never in an AC.
- **User language in ACs, code names in Implementation.** Write "when the balance hits zero the action stops", not "`AutoAction` checks `balance<=0`". The forbidden-token rule (`ambiguity-checks.md`) keeps the two layers separate.
- **The smallest design that hits the goals.** Don't spec aspirational features with no backing system.

## Phase 4: Clarify sweep (clean-context, the crown jewel)

Dispatch a clean-context reviewer in **ambiguity-hunt mode** over the written doc (it Reads the
`design.md` itself; inline nothing, no paraphrase poisoning). Pass the slug + the `design.md` path +
the relevant domain index. Close-or-defer every finding it returns, zero dangling (Resolve in place, or
an Open-Questions row with where-it-lands + resolve-by). At `easy`, this is offered at the handoff and
may be skipped if there are zero open questions; at `hard`, also run the failure-mode pass and fold the
sharpest vector into Risks.

**Depth `hard` / large feature:** instead of the inline sweep, delegate the whole review to
`/sup-design-review <doc path>` (which runs the clarify + coherence-critic + specialist panel), then fold
its mandatory changes back in.

## Phase 5: The blast-radius ADR gate

For each Approved decision in Section 4, apply the blast-radius 2-of-3 test: **irreversible** (>=3 days
to redo, e.g. a persisted-data version bump, a public schema, an API contract once consumers reference
it) / **multi-module contract** / **a legitimate non-strawman alternative existed**. 2-of-3 fires ->
write an inline `## Decision: <imperative-title>` block (Drivers cite the perf budget / an invariant /
a roadmap goal; >=2 considered options no strawman; Chosen + why; Consequences with real negatives like
"costs ~0.3ms/frame" or "adds a migration requirement"). Expect **0 to 2** per feature, NOT 5 to 12.
Don't invent drivers to manufacture a decision. Graduate to a separate ADR only for an L-sized
cross-domain decision (use `/sup-architecture-decision`).

## Phase 6: Contract section (when the surface changes)

Add a `## Contract` section ONLY if the feature changes a surface (skip-when-N/A): new public
function/API signatures, a persisted-data schema change, or a data-version-bump plan (staged in this
folder, never a live bump now). The surface is **derived** from the design's behaviors, not invented
field-by-field. Set `systems: [...]` frontmatter, which routes the implement phase to the right
scaffold + specialist. The "does this touch stored/serialized state?" question gates whether the
version-bump plan is needed.

## Phase 7: Fold the review + register

1. The doc must read as a clean, correct design, not a design with a patch layer. Apply every clarify finding directly; append a short `## Review log ([date])` audit trail (each finding + its resolution), not a separate review file. Set the frontmatter `status` and add a one-line verdict.
2. Register: add the feature under a roadmap **## Now** section (portfolio altitude; don't duplicate the design there). Update `production/session-state/active.md`.
3. Present to the user: the feature in 2-3 lines, the doc link, the size, and the Open Questions for them to answer. **STOP.** Implementation is a separate, explicitly-requested step (the implement phase: scaffold + specialist, build green, the always-on invariants).

## Rules
- **One doc, not two** — design + folded review in the same file (the `## Review log` is an audit trail, not a diff).
- **Capture verbatim, then deep-dive** — the AskUserQuestion capture + walk must actually fire; don't reconstruct the idea from a guess.
- **Fix, don't annotate** — if the clarify sweep finds a gap, fix the design; don't leave "TODO: fix this".
- **Codebase over docs** — if the doc says one thing and the code says another, trust the code; read the source if uncertain.
- **User language in ACs** — the class/module/config mapping lives in `## Implementation`, never in an acceptance criterion.
- **Open questions are for the user** — pause for scope / priority / UX answers rather than guessing.
- **Stop at the approved doc.** Per [`.claude/docs/skill-authoring.md`](../../docs/skill-authoring.md), the body owns the process; this skill ends at approval.
