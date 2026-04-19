---
name: architecture-decision
description: "Create an Architecture Decision Record (ADR) documenting a significant technical decision — context, alternatives, consequences."
argument-hint: "[decision title]"
allowed-tools: Read, Grep, Glob, Write, Edit
---

When invoked as `/architecture-decision [title]`:

## Phase 1: Scope

1. Parse the title
2. If missing, ask ONE clarifying question: "What decision are you documenting?"
3. Determine number: scan `wiki/architecture/` for `adr-NNN-*.md` files and use the next available number

## Phase 2: Gather context

Before writing, understand:
- What problem triggered this decision?
- What alternatives were considered?
- Who's affected by the choice?
- What's the blast radius if the decision turns out wrong?

Read any related design docs or existing ADRs.

## Phase 3: Write the ADR

File: `wiki/architecture/adr-NNN-<slug>.md`

```markdown
---
type: adr
status: proposed | accepted | superseded | deprecated
created: <date>
updated: <date>
tags: [adr, architecture]
---

# ADR-NNN: <Title>

**Status**: Proposed / Accepted / Superseded by [[adr-MMM-...]]
**Date**: <date>
**Deciders**: <who>

---

## Context

<Why does this decision need to be made? What's the problem, the constraints,
the forces pulling in different directions? 2-5 paragraphs.>

---

## Decision

<The decision, stated clearly in one or two sentences. Not hedged.>

<Then: a paragraph or two of HOW the decision is realized — the mechanism,
the shape, the key properties.>

---

## Alternatives considered

### Option A: <name>
**Pros:** …
**Cons:** …
**Why not:** …

### Option B: <name>
**Pros:** …
**Cons:** …
**Why not:** …

(Include at least 2 alternatives. If you only considered one option, that's
the ADR finding to document.)

---

## Consequences

### Positive
- …

### Negative / trade-offs
- …

### Neutral
- <things that aren't obviously pro/con but are worth flagging>

---

## Follow-up actions

- [ ] <concrete action from this decision>
- [ ] <another>

---

## References

<Link related ADRs, design docs, external resources>
```

## Phase 4: Register

Add the ADR to `wiki/architecture/README.md` (or `_index.md`):

```markdown
| ADR-NNN | <title> | <status> | <date> |
```

Sort by number (most recent first).

## Phase 5: Report

- File path of the new ADR
- Suggestion: mark the ADR `accepted` once the team (or the project owner) confirms

---

## Rules

- **One decision per ADR.** If you're documenting 3 things, that's 3 ADRs
- **Be decisive.** "We will use X" beats "We should probably consider X"
- **Include rejected options.** An ADR without alternatives is a weak ADR — it doesn't explain why NOT the obvious alternatives
- **Document the trade-offs.** Every decision has a cost. Name it
- **Don't edit past ADRs to reflect new decisions.** Create a new ADR that supersedes the old one. Set the old one's status to `superseded`. ADRs are a log
- **Link ADRs that depend on each other.** Forward and backward
- **Title is imperative or declarative.** "Use Postgres for durable storage" beats "Postgres?"
