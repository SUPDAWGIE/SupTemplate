---
name: design-feature
description: "Design a new feature with immediate self-review. Produces one doc with problem statement, design, implementation plan, and architecture review — all in one pass."
argument-hint: "[feature name or description]"
allowed-tools: Read, Grep, Glob, Bash, Write, Edit
---

When invoked as `/design-feature [feature-name-or-description]`:

## Overview

This skill combines design + review into one flow. It produces **one document** in `wiki/features/<name>/design.md` that contains the design AND the review findings, with all review issues already applied to the design. No separate review file.

**Output:** A single feature doc ready for implementation.

## Phase 1: Understand the request

1. Parse the feature name/description from the argument
2. If too vague (e.g. just "settings"), ask ONE clarifying question, then proceed
3. Determine folder name: lowercase-kebab (e.g. "Dev Settings Panel" → `dev-settings-panel`)

## Phase 2: Gather context

Before designing, understand the landscape:

1. Read `.claude/docs/context-management.md` for the file-is-memory approach
2. Read `wiki/index.md` (if present) and relevant domain indices
3. Read related source files the feature will touch
4. Check `wiki/features/` for related in-progress designs
5. Identify existing patterns the feature should follow (naming, architecture, config style)

**Goal:** don't design in a vacuum. Know what exists.

## Phase 3: Design the feature

Write `wiki/features/<name>/design.md` with standard frontmatter (`type: feature`, `status: design`, `created:`, `updated:`, `tags:`):

```markdown
# Feature: <Name>

**Status**: Design
**Created**: <date>

---

## Problem Statement
<What problem does this solve? Be specific — not "things are bad" but
"X causes Y which blocks Z">

---

## Design

### Overview
<High-level solution in 2-3 sentences>

### Architecture
<Component diagram, data flow, integration points>

### Key Classes / Modules
| Name | Type (new/modified) | Responsibility |
|---|---|---|

### Key Code
<Snippets for the core pattern. Only the interesting parts, not boilerplate>

### Integration Points
<How this connects to existing systems — which files change, which APIs are called>

---

## Implementation Plan

### Phase 1: MVP
- [ ] Task (specific and actionable)

### Phase 2: Expansion (when needed)
- [ ] Task (mark clearly if it needs system integration that doesn't exist yet)
```

### Design rules

- **Follow existing project patterns** — check how similar things are done
- **Use real names** — match the project's naming convention
- **Show code that matters** — the tricky integration, not boilerplate
- **Mark new vs modified** — make it clear which classes are new, which exist
- **Phase 1 must be shippable** — if Phase 2 never happens, Phase 1 still delivers
- **Don't spec aspirational features** — mark future items with what system work is needed first

## Phase 4: Self-review (immediate)

Switch hats. Review your own design as if you didn't write it. Check against the codebase, not just the doc.

### 4a: Sanity check

- Does the solution actually solve the stated problem?
- Is the complexity proportional to the problem?
- Are there YAGNI violations?
- Does every new class have a clear reason to exist?

### 4b: Technical validation

- **API correctness**: read the relevant library/framework docs if uncertain — don't guess
- **Pattern compliance**: follow project patterns from `CLAUDE.md` and `.claude/rules/`
- **Integration risk**: do the modified systems have other consumers?
- **Error handling**: graceful fallback or silent failure?
- **Testability**: can this be tested in isolation?

### 4c: Pragmatism check

- Could Phase 1 be even smaller?
- Simpler alternative that captures 80% of the value?
- Blast radius if the implementation has a bug?
- Rollback easy?

## Phase 5: Apply review findings

**Do NOT produce a separate review document.** Instead:

1. Fix all issues directly in the design (update code snippets, architecture, plan)
2. Append a `## Design Review` section at the bottom:

```markdown
## Design Review (<date>)

### Issues Found & Resolved

| # | Severity | Issue | Resolution |
|---|---|---|---|
| 1 | MUST/SHOULD/COULD | What was wrong | How it was fixed in the design above |

### Verdict: APPROVE | APPROVE WITH CHANGES
```

3. Update status to `APPROVE` if clean, or `APPROVE WITH CHANGES` if deferred concerns remain

**Key principle:** the final doc should read as a clean, correct design — not a design with a patch layer. The review section is an audit trail, not a diff.

## Phase 6: Register the feature

Add to `wiki/features/_index.md` under the Design table:

```markdown
| [[features/<name>/design|Display Name]] | Brief hook describing the feature |
```

---

## Rules

- **One doc, not two.** Design and review in the same file
- **Fix, don't annotate.** If review finds a bug, fix the design. Don't leave "TODO: fix this" in code snippets
- **Be honest in self-review.** The goal is catching real issues, not rubber-stamping
- **Proportional depth.** Simple config class ≠ new subsystem. Match review depth to risk
- **Project-specific checks.** Always reference `.claude/rules/` and any `wiki/concepts/` patterns
- **No hallucinated issues.** Only flag problems you can justify with evidence. If uncertain, phrase as "Verify: does X handle Y?"
- **Codebase over docs.** If a doc says one thing and the code says another, trust the code
