# Socratic loop, batch validation + 4-state machine + edits-log

> **Reference-only.** Not a skill, it has no `SKILL.md` and never triggers. Skills that run a
> Socratic validation pass over a `design.md` (`/sup-design-feature`, `/sup-improve`) read this file
> for the canonical machine and keep only a short **delta** of their own section list. The clean-
> context coherence critic ([`../agents/design-critic.md`](../agents/design-critic.md)) consumes the
> edits-log this loop produces.

## When to use this protocol

Use the section-by-section protocol below only when the owner explicitly asks for that style of
interactive design review. It is not a required stage for ordinary design work or full
`/sup-autopilot`. Otherwise resolve material unknowns directly under `CLAUDE.md` and
[`interview-depth.md`](./interview-depth.md), honor prior approval, and persist at meaningful
milestones. The section cadence below applies only inside the chosen sitting; it adds no approval or
commit gates to the wider task.

## What it is

The Socratic loop is a structured dialogue with the owner over each **section / group** of the
`design.md`, run section by section:

1. The skill **renders the whole proposed section in one message**, then numbers the decisions inside it (the big picture before any per-decision commitment).
2. It asks **one decision at a time** via `AskUserQuestion` (phrasing per [`ask-style.md`](./ask-style.md)).
3. The owner picks one of **4 actions**: **Approve as-is** / **Edit** / **Save as open question** / **Drop**.
4. The skill **applies the transition in memory**, keeps an **edits-log**, and only at section end writes to disk.
5. Cross-section contradictions are caught later by the clean-context critic, not by re-walking.

## Contract, batch-per-section, not per-decision-across-sections

For each section / group in order, the skill:

1. **Render the full proposed section** in one message: body text plus a numbered list of the decisions it contains. The owner sees the whole shape before any per-decision commitment (so they catch duplicates / gaps / drop-the-whole-section problems early).
2. **Walk per-decision resolutions**: one `AskUserQuestion` per decision, using the 4-state machine below.
3. **Apply transitions** to the in-memory section as each resolution arrives.
4. **Run any per-skill gate** on Approved decisions (e.g. the blast-radius 2-of-3 check that spawns an inline `## Decision` block). Edit / Drop / Save-as-OQ do not trigger gates.
5. **Move to the next section.** The skill **never returns** to a written section: cross-section drift is the critic's job, not a re-walk.

On-disk artifacts are **not touched** mid-section. Everything before the section is resolved is in-memory. **Commit cadence**: one commit per finished `design.md` (matching the `status: design|wip|shipped` frontmatter flow), NOT one commit per section. The disk write is the section boundary; the commit is the doc boundary.

## The 4-state machine (uniform across every decision-type)

- **`Approve as-is`**: keep the decision verbatim. No edits-log entry (Approved is the baseline). Run the per-skill gate if any. Move on.
- **`Edit`**: the owner supplies new wording / value in one go; the skill regenerates the decision under the new constraint and asks **once more** (single-iteration cap, the second answer is final). Log entry `action: "edit"`.
- **`Save as open question`**: the decision leaves its native section and a row is appended to the doc's Open Questions table:

  ```
  - [ ] <headline>? Default now: <X>. Lands in: <a roadmap "Later" row | a TODO | the design's Risks>. Resolve by: <stage trigger like "before /sup-build" OR YYYY-MM-DD>.
  ```

  **Where-it-lands + resolve-by are mandatory** (issue a follow-up `AskUserQuestion` to capture both). For a solo dev, "owner" becomes **where-it-lands** (a destination on disk, not a name) and "due" becomes a **stage trigger** ("before `/sup-build`", "before the perf pass") or a date. The **Default-now** field is the killer feature: it lets the owner defer without blocking, because the skill already has a working answer to proceed on. If either where-it-lands or resolve-by is left blank, **downgrade to `Drop`** with an explicit warning. Log entry `action: "save_as_oq"`. **No gate**, a defer is not an accepted decision.
- **`Drop`**: the decision is removed. Two sub-paths:
  - **Mandatory decision** (one every feature of this kind must make, e.g. the schema-version plan when a persisted field changes): re-ask **once** with a reframed option set. A second drop escalates to `Save as open question` with a skill-suggested where-it-lands + resolve-by and a warning.
  - **Optional decision**: leave it out, no replacement.
  - Log entry `action: "drop"` (`after: null`).

Each option `label` is the **next mechanical step**; each `description` explains what the skill will do, see [`ask-style.md`](./ask-style.md).

## Edits-log (mandatory)

After each `Edit` / `Drop` / `Save as open question` (NOT `Approve`), append one entry:

```
{decision_id: "DEC-<section>-<short-id>",
 action:      "edit" | "drop" | "save_as_oq",
 before:      "<verbatim wording/value before the action>",
 after:       "<verbatim wording after, for save_as_oq this is the OQ-row text incl. where-it-lands + resolve-by, for drop, null>",
 owner_reason:"<the rationale the owner gave, verbatim>"}
```

`Approve` decisions stay out of the log, they are the baseline. The log is the **sole** signal the clean-context critic uses to detect upstream-coherence drift caused by owner edits. Without it the critic has no input for its F-classes (F4 silent-edits is literally "body differs from both before and after with no log entry"). If the owner gives no reason on `Drop` / `Save as OQ`, re-prompt once: verbatim wording matters to the critic.

## Cadence

- A 1-line mini-recap of decisions so far every ~5 questions, so the owner sees the dependency chain without scrolling.
- **Question volume scales with the interview-depth dial** ([`interview-depth.md`](./interview-depth.md)): `easy` decides the reversible calls itself and walks only the irreversible / high-stakes ones (stating its assumptions in a ledger), `medium` walks every real decision, `hard` walks every decision and foregrounds each trade-off. Volume only: the disk-write discipline, the edits-log, and any coverage floor are unaffected by depth.
- **Question volume also scales with `size:`** (XS/S lean on `<!-- N/A -->` and inline notes; M+ walk every decision). Size and depth compound: an XS feature at `easy` asks the least; an L feature at `hard` asks the most.

## Exit condition

A section is done when every decision in it has exactly one resolution applied, the resolved content plus any gate-spawned `## Decision` blocks are on disk, and the edits-log has no pending entries. The whole pass is done when all sections are written and (for skills that run one) the critic phase has been dispatched, see [`../agents/design-critic.md`](../agents/design-critic.md).

## Per-skill delta (what each consuming skill defines locally)

A consuming skill supplies only:

- **Section / group list** walked in order (the `design.md` section set: Intent + goals / Constraints / System-interaction / Solution-strategy + decisions / Runtime-flow / Risks + open questions).
- **Decision-types catalog** for this artifact (e.g. design-strategy / building-block / cross-cutting / quality-scenario / risk).
- **Per-skill gate** run on Approved decisions, if any (the blast-radius 2-of-3 check, see the workflow doc's ADR rule).
- **Open-Questions table location** (which section absorbs `save_as_oq` rows).

Everything else (the 4-state machine, the edits-log schema, the cadence, the disk-write discipline) comes from this file.
