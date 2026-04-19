---
name: design-review
description: "Multi-perspective design review using parallel subagents. Dispatches specialists, synthesizes findings, produces a unified verdict."
argument-hint: "[feature-doc-path or feature-name]"
allowed-tools: Read, Grep, Glob, Bash, Agent, Write, Edit
---

When invoked as `/design-review [feature-doc-or-name]`:

## Phase 1: Locate the design doc

1. If a full path is given, read it directly
2. If a feature name: check `wiki/features/<name>/design.md`
3. If not found: ask the user for the path

Read the full document into memory — you'll pass it to subagents.

## Phase 2: Gather context bundle

Before dispatching reviewers, assemble a context bundle they'll all need:

- Read classes/files referenced in the design doc
- Read `.claude/rules/` for relevant coding standards
- Check `wiki/concepts/` (if present) for related gotchas
- Identify which existing systems are modified vs created new

Compose a `CONTEXT_BRIEF` (under ~2000 words) containing:
- The full design doc text
- Key existing code patterns (cited as `file:line`)
- Relevant rules or gotchas
- List of systems being modified

## Phase 3: Dispatch parallel reviewers

Launch 3-5 reviewers **in a single message** (this is what makes them parallel). Select based on the design's concerns:

| Reviewer | When to include |
|---|---|
| `software-architect` | Always — SOLID, coupling, abstractions |
| `test-automation` | Any feature with non-trivial logic or state |
| `build-debugger` | Changes to build system, configuration, dependencies |
| `general-purpose` (pragmatist) | Any feature — ROI, scope, shippability |
| `general-purpose` (security) | Anything touching auth, data, I/O, secrets |
| Project-specific specialist | If the project has domain agents |

### Standard reviewer prompt template

```
You are reviewing a design for [PROJECT_NAME].

DESIGN DOC:
<paste CONTEXT_BRIEF>

YOUR REVIEW MANDATE — [dimension]:
<5-10 specific questions relevant to this reviewer's lens>

OUTPUT FORMAT:
## [Dimension] Review
### Issues Found
- [MUST/SHOULD/COULD] — [issue] — [suggested fix]
### Score: [1-5] — [1-line rationale]

Target ~500 words. For large features (10+ classes, multiple subsystems), expand up to 1000. Be specific — cite files, modules, functions.
```

**IMPORTANT:** Use a single message with multiple `Agent` tool calls for parallel dispatch. Sequential defeats the purpose.

## Phase 4: Synthesize

Once all reviewers return:

### 4a: Deduplicate

Multiple reviewers may flag the same issue. Merge duplicates, keep the strongest phrasing.

### 4b: Resolve contradictions

If an architect says "add abstraction" and a pragmatist says "YAGNI", resolve by:
- Safety concerns always win
- Non-safety: favour pragmatism for small teams / solo dev

### 4c: Integration risk matrix

| System Modified | Risk Level | Flagged By | Mitigation |
|---|---|---|---|

### 4d: Assumption register

| # | Assumption | Confidence | Impact if Wrong |
|---|---|---|---|

## Phase 5: Final verdict

### Scoring table

| Dimension | Score | Reviewer | Notes |
|---|---|---|---|

### Overall verdict (one of):

- **APPROVE** — Ship it. Minor suggestions only
- **APPROVE WITH CHANGES** — Good design, specific issues must be addressed
- **RETHINK** — Core approach sound but significant gaps
- **REJECT** — Fundamental issues; suggest better direction

### Mandatory changes (from all reviewers, deduped)

1. **[MUST]** <change> — flagged by <reviewer(s)>

### Recommended improvements (non-blocking)

1. **[SHOULD]** <improvement>

### Suggested next steps

1. <Concrete action>
2. <Implementation order>
3. <Testing strategy>

## Phase 6: Update session state

Update `production/session-state/active.md`:
- Feature reviewed
- Verdict
- Count of mandatory changes

---

## Rules

- **Launch all reviewers in ONE message.** Sequential defeats parallelism.
- **Be constructive, not adversarial.** Goal: ship better, not find fault
- **Every criticism needs a suggested fix.** "This is wrong" without "do this instead" isn't actionable
- **Distinguish blocking from non-blocking.** Don't hold up good designs for cosmetic issues
- **No hallucinated issues.** Only flag problems justified by evidence. If uncertain, phrase as question
- **Proportional depth.** 20-line change ≠ new subsystem
