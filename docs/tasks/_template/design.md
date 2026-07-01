---
type: feature
status: design
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [feature, <area>]
---

# Feature: [Feature Name]

Anchor doc for a **feature** task. This whole folder (`docs/tasks/<name>/`) holds every doc for
this task: this design plus any handoffs, reviews, plans, and findings. See `docs/README.md` for the
task-first rule. `/sup-design-feature` scaffolds this file; `/sup-design-review` populates the review section.

---

## Problem Statement

<What problem does this solve? Be specific. Not "things are bad" but "X causes Y which blocks Z".>

---

## Design

### Overview

<High-level solution in 2-3 sentences.>

### Architecture

<Component outline. Show data flow with arrows. Call out which components are new vs modified.>

```
(ASCII or bullet tree)
```

### Key Modules

| Name | Type (new/modified) | Responsibility |
|---|---|---|
| `src/example` | new | Handles the new behaviour |
| `src/existing` | modified | Adds a hook for the new path |

### Key Code

<Snippets for the CORE pattern only. Not boilerplate. Just the interesting integration points.>

### Integration Points

<How this connects to existing systems. Which APIs are called. Which events are raised.>

---

## Implementation Plan

### Phase 1: MVP

The minimum that delivers value. If Phase 2 never ships, Phase 1 still pays off.

- [ ] Task 1 (specific, actionable)
- [ ] Task 2

### Phase 2: Expansion

- [ ] Later task (mark if it depends on a system that does not exist yet)

---

## Non-goals

<What this feature deliberately does NOT do. Helps future-you resist scope creep.>

---

## Open Questions

<Undecided things, flagged for review.>

---

## Design Review (YYYY-MM-DD)

<Run `/sup-design-review` to populate this, or review manually.>

| # | Severity | Issue | Resolution |
|---|---|---|---|

**Verdict:** (APPROVE | APPROVE WITH CHANGES | RETHINK | REJECT)

---

## References

<Links to related decisions, PRs, commits, upstream discussions.>
