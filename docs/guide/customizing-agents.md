# Customizing agents

Agents are specialized personas Claude dispatches for specific tasks via the `Agent` tool (`subagent_type: <name>`). Each lives in `.claude/agents/<name>.md` with YAML frontmatter + a system-prompt body.

---

## The 7 default agents

The template ships **7 generic, domain-agnostic agents** ([`.claude/agents/_index.md`](../../.claude/agents/_index.md) is canonical; [`README.md`](../../.claude/agents/README.md) covers authoring):

| Agent | Model | Use for |
|---|---|---|
| `software-architect` | `opus` | High-level architectural decisions, SOLID / DRY / KISS / YAGNI, code-smell detection, refactoring. Has the `Agent` tool, so it can orchestrate multi-domain reviews. |
| `build-debugger` | `inherit` | Build failures — isolates the first error, classifies it, proposes the minimal fix. |
| `test-automation` | `inherit` | Writing tests, test strategy, flake triage, coverage gaps. |
| `llm-ai-specialist` | `inherit` | Maintaining Claude Code infra — agents, skills, hooks, prompts. |
| `design-clarifier` | `opus` | Clean-context adversary — ambiguity hunt over a design doc (Mode A) or failure-mode hunt over a raw idea (Mode B). Read-only. |
| `design-critic` | `opus` | Clean-context coherence critic — cross-section drift, edit damage, structural gaps, invariant leaks. Read-only. |
| `design-paraphraser` | `inherit` | Clean-context reader — restates a design from the document alone, so a gap between it and the brief shows. Read-only. |

The clean-context readers are **not** invoked directly — the design skills dispatch them. Every written `design.md` gets `design-paraphraser`; the other reviewers are picked for the design's actual risks.

One more ships in `.claude/agents/optional/`: `frame-describer`, a blind describer of screenshots. Move it up to enable it.

The template ships **no project-specific specialists on purpose** — you add your own as the domain grows.

---

## Anatomy

```yaml
---
name: agent-name
description: "One search-friendly sentence naming the situations that should route here"
model: inherit
tools: Read, Edit, Write, Grep, Glob
---

# Agent Display Name

You are a [role] specializing in [domain]. [Core responsibility].

## Your expertise
...

## Critical patterns
...

## Response style
...

## Before making changes
...

## Related agents / skills
...
```

---

## Frontmatter

| Field | Purpose | Options |
|---|---|---|
| `name` | Filename match (without `.md`) | kebab-case |
| `description` | The **trigger** — what the orchestrator reads when deciding whether to dispatch | 1 search-friendly sentence |
| `model` | Which model runs this agent | `inherit` (default), `opus`, `sonnet`, `haiku` |
| `tools` | Whitelist of allowed tools | comma-separated, or omit to inherit everything |

### `description` is a trigger

Write it as one sentence naming the **situations and phrasings** that should route to this agent, not a summary of its process. It answers "should the orchestrator dispatch this agent now?" — not "what does the agent do?".

### Model selection

- `inherit` — tracks the session's active model. **Best default.**
- `opus` — architecture-grade reasoning, multi-system decisions, high-stakes adversaries. Use sparingly.
- `sonnet` — most implementation work.
- `haiku` — trivial content generation, fill-in-the-blanks.

Only three shipped agents are pinned to `opus` (`software-architect`, `design-clarifier`, `design-critic`) — high-stakes reasoning that must not silently drop to a cheaper tier. The rest use `inherit`.

### Tool minimalism

List only what the agent actually needs. Over-permissioning is a quality signal — a review-only agent with `Write` is a red flag.

- Analysis / review-only agent: `Read, Grep, Glob`
- Code-modification agent: add `Edit, Write`
- Build / test runner: add `Bash`
- Orchestrator: add `Agent`

---

## Writing the body

### 1. Be specific about role

```markdown
❌ You help with code.
✅ You are a build-system specialist for [PROJECT_NAME]. You diagnose build
   failures, classify them by category, and propose minimal fixes.
```

### 2. Enumerate expertise

```markdown
## Your expertise

- **Compiler errors**: syntax, type resolution
- **Linker errors**: missing symbols, duplicate definitions
- **Dependency errors**: version conflicts, missing packages
- **Configuration errors**: env vars, paths, permissions
```

### 3. Show critical patterns with examples

```markdown
## Critical patterns

### Pattern 1: identify the first error
Build output cascades. The first error is root cause; the rest are consequences.

❌ Don't: paste the whole log and commentate
✅ Do: "First error: src/auth.ts:42 — <message>"
```

### 4. Define response style

```markdown
## Response style

- Cite file:line always
- Show the error, classify it, propose the fix
- Confirm by re-running; don't declare victory from the diff alone
```

### 5. Add guardrails

```markdown
## Before making changes

1. Read the build output end-to-end, don't skim
2. Open the file at the first error and read ≥20 lines of context
3. Check recent commits: was this introduced by the last edit?
```

### 6. Cross-reference

```markdown
## Related agents / skills

- **`software-architect`**: when the failure reveals a deeper design issue
- **`/sup-build` skill**: captures build output with parsing
```

---

## Adding a domain specialist

This template is deliberately domain-agnostic. A downstream project adds its own specialists — a `payments-specialist`, a `frontend-widget-expert`, a `data-pipeline-engineer`, whatever the domain needs. To add one:

1. **Copy the template.** `cp .claude/agents/_template.md .claude/agents/<agent-name>.md`
2. **Pick a model.** `inherit` for most; `opus` only for architecture-grade reasoning or high-stakes adversaries; `sonnet` / `haiku` to cap cost on a narrow, mechanical agent.
3. **Scope the `description` as a trigger** — one search-friendly sentence naming the situations that should route here.
4. **List minimal `tools`.** Only what the role needs.
5. **Register it.** Add a row to `_index.md` **and** `README.md`; add a one-line dispatch tip to `CLAUDE.md` if the agent is high-frequency.
6. **Park it in `optional/` first** if it's experimental — move it up to `.claude/agents/` to enable.

Prefer evolving the existing set over adding new agents. A new agent is justified only when a distinct persona + tool set + model tier genuinely differs from every agent already on the roster.

Test by dispatching:

```
Use the <your-name> agent to [some test task].
```

Claude should invoke the agent (or explain why the task doesn't fit its scope — useful feedback).

---

## Promoting an optional agent

`optional/` ships `frame-describer`. Enable it, or any agent you park there, by moving it up:

```bash
mv .claude/agents/optional/<name>.md .claude/agents/<name>.md
```

Then move its row from any Optional listing into the default table in `_index.md` and `README.md`.

---

## Anti-patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| Wall of text | Low signal | Tables, bullets |
| Vague instructions | Inconsistent output | Specific examples |
| Missing gotchas | Repeated mistakes | Document critical issues |
| No file references | Lost context | Add a "Key files" section |
| Over-documentation | Token waste | Concise, link to wiki |
| Wrong model | Cost vs quality | `inherit` most of the time |
| Tools bloat | Weak security posture | Least privilege |
| Description summarizes process | Won't trigger reliably | Rewrite as a situation trigger |

---

## When NOT to add an agent

If the task can be:

- Done by a general prompt → no agent needed
- Done by an existing agent + slightly different prompt → extend the existing agent
- Done by a skill (phased workflow) → use a skill, not an agent

Agents are for **persistent personas**. Skills are for **repeatable workflows**. When in doubt, start with a skill.

---

## Related

- `.claude/agents/_template.md` — the starter scaffold
- [`.claude/agents/_index.md`](../../.claude/agents/_index.md) — the canonical roster
- [`.claude/agents/README.md`](../../.claude/agents/README.md) — authoring + registration
- [customizing-skills.md](customizing-skills.md) — for skills (the other customization surface)
