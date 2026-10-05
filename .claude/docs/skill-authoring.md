# Skill authoring — [PROJECT_NAME]

How to write and edit `.claude/skills/*/SKILL.md`. `.claude/skills/` is canonical;
`.agents/skills/` is the generated mirror other clients discover. Follow `CLAUDE.md` for execution,
approval and verification policy: a skill adds domain knowledge and useful procedure, not a
competing universal workflow. The `llm-ai-specialist` agent reads this before editing a skill.

## Discovery: the description routes, the body works

The `name` and `description` are loaded before the skill is selected; the body loads only after.
Describe the capability and when to use it, with a boundary only where a similar skill would
otherwise be picked ("for an existing system use /sup-improve"). Keep it short and discriminating.
A particular `Use when` prefix is not required.

**Keep process out of the description.** If the description narrates the steps, the model tends to
follow that abbreviated version and skip the body. Steps, gate counts, tool chains, examples and
review recipes live in the body or its references. Before shortening a description, confirm the
body already states every capability and approval boundary you are removing from it.

```
# Leaks process (the model may do the short version and skip the body)
description: "Investigates code and docs, writes a fix doc, runs a subagent review, stops before implementing."

# Routes (the body owns the process)
description: "Investigate a bug and produce a fix plan; implement only when the owner asks to land the fix."
```

## Body and references

- State the desired outcome, the project context the model cannot infer, the meaningful decision
  points and the few constraints that determine correctness. Assume the model can reason and code.
- Avoid role credentials, generic expertise lists, fixed reviewer counts, question quotas and
  universal checklists derived from one incident.
- Keep non-obvious operational recipes where correctness needs them (exact commands, transport or
  API caveats, concurrency and persistence rules, visual verification). Keep one maintained source
  per procedure and link it at the point of need.
- Large mode-specific schemas or examples go in linked references with an explicit when-to-read
  condition. Do not turn a short self-contained skill into a router.
- Inherit the session model unless a supported host-specific exception is justified; never embed
  concrete model IDs. Respect plan-only intent and prior authorization.
- Define completion and the relevant verification, including what to report when a check is
  unavailable. Do not add approval gates because work could be delegated or because a skill is long.

## Validation

- **Small wording or metadata edit:** valid frontmatter, supported fields preserved, `name:` matches
  the folder and carries the project's skill prefix (see [`../skills/README.md`](../skills/README.md)),
  links resolve, the trigger still discriminates. Re-sync the mirror (`scripts/sync-agent-skills.sh`,
  then `--check`) and update `.claude/skills/README.md` if the skill set or routing changed.
- **Substantial workflow change:** compare realistic requests under the baseline and the candidate
  instructions. A decision replay by an independent agent can reveal routing or approval problems;
  only an execution test establishes runtime behavior or cost. Keep those evidence types separate,
  use isolated fixtures, report observed failures and revise narrowly.
- A small reversible edit needs no mandatory subagent and no test written merely to assert its
  wording. Rank substantive findings by severity without a quota, keep working records task-local,
  and do not add another framework to maintain the skills themselves.
