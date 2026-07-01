---
name: sup-reverse-document
description: "Generate design or architecture documentation from existing code. Analyzes implementation, asks about intent, produces a doc."
argument-hint: "[target: class name, file path, or module]"
allowed-tools: Read, Grep, Glob, Bash, Write
---

When invoked as `/sup-reverse-document [target]`:

## Phase 1: Scope the target

Determine what's being documented:

- Single class / module: read the file
- Directory / subsystem: enumerate files, pick the entry points
- Feature: find the spine (main handler, main class) and follow outward

If ambiguous, ask for clarification.

## Phase 2: Read everything relevant

Read the target and its direct dependencies / consumers:

- The target's source
- Types / interfaces it references
- Callers (what invokes it) — `grep -rn '<name>(' <source-root>`
- Tests (they reveal intended behaviour)

Build a mental model: what does it do? How? What are the boundaries?

## Phase 3: Ask about intent

Code shows **what**. Docs should explain **why**. Ask the user:

- What problem does this solve?
- Who's the primary consumer?
- What's the history? (replaces something? version 2 of an old approach?)
- Any invariants or contracts that aren't obvious from the types?
- Known limitations / gotchas?

If the user can't answer, note that — the doc will have gaps marked "intent unclear".

## Phase 4: Write the doc

Target: `wiki/<domain>/<target-name>.md` (the durable knowledge base).

Ask the user where they want it, or choose a sensible default.

```markdown
---
type: system
status: active
created: <date>
updated: <date>
tags: [<domain>, reverse-documented]
---

# <Target>

## Overview
<1-2 paragraph summary — what this is, why it exists, who uses it>

## Public API
<Signatures + short descriptions. Don't re-document what the signatures already show.>

## Architecture
<Component diagram or text. Data flow. Dependencies.>

## Key invariants
<What MUST always be true. Not enforced by types — the operational contract.>

## Usage
<Example call site, realistic>

## Extension points
<Where to add new behaviour without touching core>

## Gotchas
<Observed traps. Use real quotes from the user's Phase 3 answers.>

## Related
<Other systems that interact with this one>

## TODO
<Gaps the user couldn't fill in Phase 3>
```

## Phase 5: Review with the user

Show the draft. Ask:
- Is the overview accurate?
- Are the key invariants the right ones?
- Any gotchas to add?

Revise. Then save.

---

## Rules

- **Don't just narrate the code.** If the doc reads as "this function does X, then Y, then Z", it's redundant with the code. Extract the WHY, not the WHAT
- **Flag gaps honestly.** If intent is unknown, write "intent unclear — verify with <owner>" rather than a plausible guess
- **Reference code, don't reproduce it.** "See `src/auth/session.ts:120-145` for the refresh logic" beats a 25-line code block in the doc
- **Skip trivia.** Private helpers, utility types, obvious accessors don't need documentation in the overview
- **Check for existing docs first.** If there's already a `wiki/.../target.md`, offer to update it, not replace it
