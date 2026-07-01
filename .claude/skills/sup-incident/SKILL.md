---
name: sup-incident
description: "Use when the user wants to work through an incident or postmortem: capturing symptoms, reproduction, root cause, fix, and prevention. Writes to wiki/debug/."
argument-hint: "[incident name or description]"
allowed-tools: Read, Grep, Glob, Bash, Write, Edit
---

When invoked as `/sup-incident [name-or-description]`:

## Phase 1: Scope

1. Parse the name/description
2. Ask for the user's initial summary: what went wrong, when, what's the user impact
3. Determine folder: `wiki/debug/<slug>/` (lowercase-kebab)

## Phase 2: Create the postmortem skeleton

Write `wiki/debug/<slug>.md` (or `wiki/debug/<slug>/postmortem.md` for large incidents):

```markdown
---
type: incident
status: active | resolved | monitoring
created: <date>
updated: <date>
tags: [incident, debug]
---

# Incident: <Name>

**Status**: Active / Resolved
**Severity**: SEV0 (critical) | SEV1 (high) | SEV2 (moderate) | SEV3 (low)
**Timeline**: <start> → <end or ongoing>

---

## Summary
<One paragraph: what happened, user-facing impact, current state>

---

## Symptoms
- <What users / operators / monitors observed>
- <Error messages, log patterns, metric spikes>

## Reproduction
<Steps to reproduce, if known. "Not reproducible" is a valid answer>

## Timeline (UTC)
- <HH:MM> — event
- <HH:MM> — event

## Diagnosis
<What was investigated, in what order. Dead ends included>

## Root cause
<The actual cause. Be precise — "deployment broke prod" isn't a root cause>

## Fix
<What was changed. Link to PRs / commits>

## Verification
<How the fix was verified. Logs, metrics, test runs>

## Prevention
<What we'll change so this doesn't recur: alerts, tests, docs, process>

## Action items
- [ ] <Concrete action with owner>
- [ ] <Another>

## Related
<Links to similar past incidents, runbooks, design docs>
```

## Phase 3: Fill in what's known now

Don't try to fill everything on first pass. Write what you know; mark the rest TODO.

## Phase 4: Investigate

Use the structure to guide investigation:

1. Reproduce if possible
2. Check logs, metrics, recent deploys, recent config changes
3. Form a hypothesis, test it
4. Iterate

Delegate to specialist agents for deep dives:
- `build-debugger` — for build/deploy incidents
- `software-architect` — for design-level root causes
- Domain-specific agents if the project has them

## Phase 5: Document as you go

Update the postmortem after each investigation step. The file is the audit trail.

## Phase 6: Close out

When resolved:
- Set `status: resolved`
- Fill every section (no TODOs remain)
- List action items with owners
- Update `wiki/debug/README.md` (or index) if one exists
- Link from the root cause area's docs (e.g. if it was a DB issue, link from `wiki/core/database.md`)

---

## Rules

- **Blameless.** Postmortems describe what happened and why — not who to yell at
- **Precise root cause.** "Deploy broke prod" isn't a root cause. "The deploy script overwrote `DATABASE_URL` because the env var was shadowed by a new config file" is
- **Action items must have owners.** An action item without an owner won't happen
- **Don't delay writing.** Start the postmortem during the incident, not after. Memory decays
- **Don't invent details.** If you don't know when X happened, write "unknown" — not a plausible guess
- **Link evidence.** Every claim should link to a log snippet, commit, or metric
