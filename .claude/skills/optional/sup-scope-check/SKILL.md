---
name: sup-scope-check
description: "Analyze a feature for scope creep by comparing current implementation against the original design doc. Flags additions and quantifies bloat."
argument-hint: "[feature name]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-scope-check [feature-name]`:

## Phase 1: Locate the design doc

`docs/tasks/<feature-name>/design.md`. If not found, ask the user for the path or feature name.

## Phase 2: Read the design

Extract from the design doc:
- Problem statement
- Key classes / modules listed
- Implementation plan (Phase 1 MVP + later phases)
- Any explicit non-goals

## Phase 3: Map design to implementation

For each class / module mentioned in the design, find it in the codebase:

```bash
grep -rn "<class-name>" src/ lib/ 2>/dev/null
```

Check:
- Does it exist?
- Is it in the place the design said it would be?
- What's its current size?

## Phase 4: Find everything else

Find source files that:
- Appear in git log for this feature's commits (look for `<feature-name>` in commit messages)
- Sit in directories implied by the feature

Enumerate what was added BEYOND the design.

## Phase 5: Classify

| Category | Meaning |
|---|---|
| **On-plan** | Listed in design, matches |
| **On-plan extension** | Builds on design; not explicitly listed but obviously needed |
| **Design-drift** | Added during implementation; not in design, not obviously needed |
| **Out-of-scope** | Unrelated to the feature; shouldn't be in these commits |

## Phase 6: Report

```
Scope Check: <feature-name>

Design scope:
  <N> classes / modules
  <P> phases in the plan

Current implementation:
  <M> classes / modules total
    On-plan: <a>
    On-plan extension: <b>
    Design-drift: <c>
    Out-of-scope: <d>

### Scope delta

On-plan (as designed):
  - path/to/file.ext — <original design intent>

On-plan extension (justified additions):
  - path/to/file.ext — <why it's needed>

Design-drift (new, unplanned):
  - path/to/file.ext — <what it does>
    Severity: HIGH / MED / LOW
    Recommendation: keep / extract to separate feature / cut

Out-of-scope (unrelated):
  - path/to/file.ext — <why it doesn't belong here>
    Recommendation: move to its own PR / feature
```

## Phase 7: Verdict

- **ON SCOPE** — implementation matches design; minor extensions justified
- **MINOR DRIFT** — some design-drift; document in the design doc as scope change
- **MAJOR DRIFT** — significant unplanned additions; split into multiple features
- **OFF SCOPE** — implementation bears little resemblance to design; re-design or cancel

---

## Rules

- **Don't moralize.** Scope drift is normal. The skill measures, doesn't judge
- **Design intent matters.** A non-goal in the design that was violated is more serious than a silent addition
- **Size matters.** A 200-line drift in a 10k-line feature is noise. A 200-line drift in a 300-line feature is most of the feature
- **Suggest the fix.** Don't just flag drift — propose split, document, or cut
