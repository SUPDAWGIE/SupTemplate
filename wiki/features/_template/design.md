---
type: feature
title: "Feature: [Feature Name]"
status: design
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [feature, <domain>]
---

# Feature: [Feature Name]

**Status:** Design
**Created:** YYYY-MM-DD

---

## Problem Statement

<What problem does this solve? Be specific. Not "things are bad" but "X causes Y which blocks Z".>

---

## Design

### Overview

<High-level solution in 2-3 sentences.>

### Architecture

<Component diagram or outline. Show data flow with arrows. Call out which components are new vs modified.>

```
(ASCII or bullet tree)
```

### Key Classes / Modules

| Name | Type (new/modified) | Responsibility |
|---|---|---|
| `src/example.ts` | new | Handles the new behaviour |
| `src/existing.ts` | modified | Adds hook for the new path |

### Key Code

<Snippets for the CORE pattern. Not boilerplate. Only the interesting integration points.>

```
// Example snippet — annotated to show the non-obvious part
```

### Integration Points

<How this connects to existing systems. Which APIs are called. Which events are raised.>

---

## Implementation Plan

### Phase 1: MVP

The minimum that delivers value. If Phase 2 never ships, Phase 1 still pays off.

- [ ] Task 1 (specific, actionable)
- [ ] Task 2
- [ ] Task 3

### Phase 2: Expansion

- [ ] Later task 1 (mark if it depends on a system that doesn't exist yet)
- [ ] Later task 2

---

## Non-goals

<What this feature deliberately does NOT do. Helps future-you resist scope creep.>

---

## Open Questions

<Things you haven't decided yet. Flagged for review.>

---

## Design Review (YYYY-MM-DD)

<Run `/design-review` to populate this section. Or do a manual review:>

### Issues Found & Resolved

| # | Severity | Issue | Resolution |
|---|---|---|---|

### Verdict

(APPROVE | APPROVE WITH CHANGES | RETHINK | REJECT)

---

## References

<Links to related ADRs, PRs, commits, upstream discussions.>
