# Customizing skills

Skills are slash commands — phased workflows Claude runs on demand. Each lives at `.claude/skills/<name>/SKILL.md` with frontmatter + phased instructions.

---

## The roster

The template ships **17 default skills** plus **7 optional** ([`.claude/skills/README.md`](../../.claude/skills/README.md) is canonical). Default, grouped:

**Design & review:** `/sup-spec` (front-door router), `/sup-design-feature`, `/sup-improve`, `/sup-diagnose`, `/sup-design-review`, `/sup-code-review`, `/sup-review-pr`, `/sup-architecture-decision`.

**Build & ship:** `/sup-build`, `/sup-test`, `/sup-commit`, `/sup-pr`, `/sup-release-notes`.

**Ops:** `/sup-session-start`, `/sup-handoff`, `/sup-incident`, `/sup-tech-debt`.

**Optional** (in `.claude/skills/optional/`, move up to enable): `/sup-hook-check`, `/sup-shadow-log`, `/sup-shadow-reset`, `/sup-test-coverage-delta`, `/sup-feature-triage`, `/sup-scope-check`, `/sup-reverse-document`.

---

## Naming: the `sup-` prefix

Skills carry the `sup-` prefix: the folder name and the `name:` field match (`sup-spec`, `sup-commit`, `sup-design-feature`, …), so they stay distinct from built-in and plugin skills. The prefix is set via `[SKILL_PREFIX]` (default `sup-`) at init.

The `validate-skill-prefix.sh` hook enforces it: a new `SKILL.md` whose `name:` lacks the prefix gets a nudge. To use a different prefix, set `[SKILL_PREFIX]` and rename every folder + `name:` to match; set it empty for no prefix (the hook no-ops when empty).

---

## Anatomy

```yaml
---
name: skill-name
description: "<when to open this skill: the situations and phrasings>"   # A TRIGGER, not a process summary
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
| `name` | Must match the folder name (+ `[SKILL_PREFIX]` if you opted in). Invocation: `/<name>` |
| `description` | The **trigger** — answers "should the model OPEN this skill now?", never a process summary |
| `argument-hint` | Optional — displayed after the skill name in completions |
| `allowed-tools` | Whitelist of tools the skill can use; keep minimal |

### `description` is a trigger

This is the load-bearing authoring rule: the description answers "should the model open this skill now?" — not "what does it do?". Name the situations and phrasings that should trigger it (a `Use when …` prefix is fine but not required). Every process step lives in the **body**, never the description. Full standard: [`.claude/docs/skill-authoring.md`](../../.claude/docs/skill-authoring.md) (also covers test-first authoring).

---

## Writing phased instructions

### Why phases?

Phases keep skill instructions predictable — the author can reason about flow, Claude follows the structure consistently, partial completion is easy to track, and revisions stay localized.

### Good phase structure

| # | Phase | What it does |
|---|---|---|
| 1 | **Parse input** | Validate args, ask ONE clarifying question if missing, resolve paths |
| 2 | **Gather context** | Read relevant files, check for prior art |
| 3 | **Do the work** | The core action — the reason the skill exists |
| 4 | **Report** | Summarize what changed, suggest next step |
| 5 | **Update state** (optional) | Write milestones to `production/session-state/active.md` |

3-6 phases is the sweet spot. If you're writing 10 phases, the skill is doing too much — split it.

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
✅ Read `.claude/rules/build.md` for the build command
✅ Write the result to `production/session-state/active.md`
```

### Guard preflight conditions

```markdown
## Phase 0: Preflight

Check `docs/tasks/` exists. If not, report and exit.
```

Don't let the skill crash on missing inputs.

---

## Adding a new skill

1. Copy `.claude/skills/_template/SKILL.md.template` to `.claude/skills/<your-name>/SKILL.md`
2. Fill in frontmatter + phased body — the `description` must be a **trigger** (see the authoring standard)
3. Add a row to `.claude/skills/README.md`
4. (Optional) Provide supporting scripts alongside `SKILL.md`
5. If you've adopted `[SKILL_PREFIX]`, name the folder and `name:` `[SKILL_PREFIX]-<your-name>`

Test with:

```
/<your-name> [args]
```

If the skill asks a question that could be answered up front, improve phase 1. If it does the wrong thing, tighten directives.

---

## Promoting an optional skill

```bash
mv .claude/skills/optional/<name> .claude/skills/<name>
```

Then move its row from the Optional table to the appropriate default section in `.claude/skills/README.md`.

---

## Supporting scripts

Skills can ship alongside supporting files:

```
.claude/skills/my-skill/
├── SKILL.md
├── helper.sh           ← invoked from SKILL.md via bash
└── template.md         ← referenced in the skill body
```

The body can say: "Run `bash .claude/skills/my-skill/helper.sh` to do X."

---

## Common traps

| Trap | Fix |
|---|---|
| Description summarizes process instead of triggering | Rewrite it as the situations that should open the skill |
| Skill does too much (3 jobs in 1) | Split into 3 skills |
| Skill dumps a long output to conversation | Write to a file instead |
| Skill asks multiple clarifying questions up front | Batch them or pick sensible defaults |
| No preflight; crashes on missing inputs | Add a Phase 0 with existence checks |
| Skill doesn't update `active.md` for milestones | Add a short state-update phase |

---

## Skill vs agent

- **Skill** = "run these phases in order" (imperative, workflow)
- **Agent** = "adopt this persona" (declarative, expertise)

When Claude invokes a skill, it follows the phases. When Claude dispatches an agent, it inhabits the agent's persona and pursues the goal freely. Many skills dispatch agents inside their phases.

---

## Related

- `.claude/skills/_template/SKILL.md.template` — starter scaffold
- [`.claude/skills/README.md`](../../.claude/skills/README.md) — full registry + naming convention
- [`.claude/docs/skill-authoring.md`](../../.claude/docs/skill-authoring.md) — the authoring standard (description-is-a-trigger, test-first)
- [customizing-agents.md](customizing-agents.md) — for agents
