---
name: sup-<name>
description: "One-line description — what this skill does and when to invoke"
argument-hint: "[optional arg hint]"
allowed-tools: Read, Grep, Glob, Write, Edit, Bash
---

When invoked as `/skill-name [arg]`:

## Phase 1: Parse input

- Check for required arguments
- If missing, ask ONE clarifying question then proceed with a reasonable default
- Resolve any paths or references

## Phase 2: Gather context

- Read relevant files
- Identify the affected systems / scope
- Check for prior art (existing docs, related features)

## Phase 3: Do the work

- The core action this skill performs
- Write to files rather than printing long output to conversation

## Phase 4: Report

- Short summary of what changed
- Next-step suggestion if any
- Update `production/session-state/active.md` if this was a milestone

---

## Rules

- **Be specific.** Directives like "Read X, then Y" not narration like "We should probably look at..."
- **Phase the work.** Don't dump a 50-step checklist; group into 3-6 phases.
- **Guard inputs.** If a required file is missing, say so clearly and stop.
- **Idempotent.** Running the skill twice shouldn't corrupt state.
- **Token budget.** Skill body is loaded on every invocation — keep it short.
