---
# Uncomment `name:` in your COPY of this file. Left commented here so the template
# itself does not register as a live agent in every session's roster.
# name: agent-name
description: "One-line trigger: the situations that should route here, and the result"
model: inherit
tools: Read, Edit, Write, Grep, Glob
---

# Agent Display Name

## Responsibility

[The bounded work this agent owns, in one or two sentences. Assume the model can reason and write
code; no credentials or generic expertise lists.]

## Context

[Project facts and references this agent needs and cannot infer. Link maintained sources
(`.claude/rules/<rule>.md`, a wiki page) and say when to read each, instead of copying them.]

## Deliverable

[The observable result, where it goes, and the verification that suits it. Label reported numbers
as measured, inherited or inferred.]

## Unique constraints

[Only the domain invariants and authorization boundaries that decide correctness, with a short
correct / incorrect example where one helps.]

## Related agents / skills

- **`<agent-name>`**: when that agent's concern dominates, hand off
- **`/skill-name`**: when the task benefits from the skill's structure

---

## Frontmatter notes

- `name` must match the filename (without `.md`).
- `description` is what the orchestrator reads when deciding to dispatch: a trigger and a result,
  with an exclusion only where routing would otherwise be ambiguous.
- `model`: keep `inherit` unless an explicit owner choice or a measured need justifies a tier alias
  the client supports. Never a concrete model ID; this field does not configure other clients.
- `tools`: list only what this agent needs. Omit `tools:` entirely to inherit the full toolset (not
  recommended for narrow-scope agents).
