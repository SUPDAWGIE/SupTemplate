# Customizing skills

Skills are slash commands — phased workflows Claude runs on demand. Each lives at `.claude/skills/<name>/SKILL.md` with frontmatter + phased instructions.

---

## Anatomy

```yaml
---
name: skill-name
description: "One-line description — shown in /help and to the orchestrator"
argument-hint: "[optional arg hint]"
allowed-tools: Read, Grep, Glob, Write, Edit, Bash
---

When invoked as `/skill-name [arg]`:

## Phase 1: Parse input
...

## Phase 2: Gather context
...

## Phase 3: Do the work
...

## Phase 4: Report
...
```

---

## Frontmatter

| Field | Purpose |
|---|---|
| `name` | Must match folder name. Invocation: `/<name>` |
| `description` | Shown in `/help` + to the orchestrator |
| `argument-hint` | Optional — displayed after the skill name in completions |
| `allowed-tools` | Whitelist of tools the skill can use; keep minimal |

---

## Writing phased instructions

### Why phases?

Phases keep skill instructions predictable:

- The author (you) can reason about flow
- The reader (Claude) follows the structure consistently
- Partial completion is easy to track
- Revisions are localized

### Good phase structure

| # | Phase | What it does |
|---|---|---|
| 1 | **Parse input** | Validate args, ask ONE clarifying question if missing, resolve paths |
| 2 | **Gather context** | Read relevant files, check for prior art |
| 3 | **Do the work** | The core action — the reason the skill exists |
| 4 | **Report** | Summarize what changed, suggest next step |
| 5 | **Update state** (optional) | Write milestones to `production/session-state/active.md` |

Some skills are more phases, some are fewer. 3-6 phases is the sweet spot. If you're writing 10 phases, the skill is doing too much — split it.

### Directives, not narration

```markdown
❌ Narrating: "In this skill, we typically want to check the git status and
   maybe also look at the files that were changed..."

✅ Directive: "Phase 1: run `git status --short` and `git diff --stat`.
   Report: branch name, count of uncommitted changes, one-line summary."
```

### Be explicit about tool invocations

```markdown
✅ Run `git log --oneline -5` and parse the output
✅ Read `.claude/rules/build.md` for the test command
✅ Write the result to `production/session-state/active.md`
```

### Guard preflight conditions

```markdown
## Phase 0: Preflight

Check `wiki/features/` exists. If not, report and exit.
```

Don't let the skill crash on missing inputs.

---

## Adding a new skill

1. Copy `.claude/skills/_template/SKILL.md` to `.claude/skills/<your-name>/SKILL.md`
2. Fill in frontmatter + phased body
3. Add a row to `.claude/skills/README.md`

Test with:

```
/<your-name> [args]
```

Claude should invoke the skill. If the skill asks a question that could be answered up front, improve phase 1. If the skill does the wrong thing, tighten directives.

---

## Promoting an optional skill

```bash
mv .claude/skills/optional/<name> .claude/skills/<name>
```

Update `.claude/skills/README.md` to move the row from Optional to the appropriate default section.

---

## Supporting scripts

Skills can ship alongside supporting files:

```
.claude/skills/my-skill/
├── SKILL.md
├── helper.sh           ← invoked from SKILL.md via bash
└── template.md         ← referenced in the skill body
```

The skill body can say: "Run `bash .claude/skills/my-skill/helper.sh` to do X."

---

## Common traps

| Trap | Fix |
|---|---|
| Skill does too much (3 jobs in 1) | Split into 3 skills |
| Skill dumps a long output to conversation | Write to a file instead |
| Skill asks multiple clarifying questions up front | Batch them or pick sensible defaults |
| Skill has no preflight / exits gracefully when inputs missing | Add a Phase 0 with existence checks |
| Skill doesn't update `active.md` for milestones | Add Phase N+1 — short state update |

---

## Skill vs agent

- **Skill** = "run these phases in order" (imperative, workflow)
- **Agent** = "adopt this persona" (declarative, expertise)

When Claude invokes a skill, it follows the phases. When Claude dispatches an agent, it inhabits the agent's persona and pursues the goal freely.

Many skills dispatch agents inside their phases. Few agents invoke skills (but they can via the `Agent` tool).

---

## Related

- `.claude/skills/_template/SKILL.md` — starter scaffold
- `.claude/skills/README.md` — full registry
- [customizing-agents.md](customizing-agents.md) — for agents
