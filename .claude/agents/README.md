# Agents

Specialized subagents for [PROJECT_NAME]. Dispatch via the `Agent` tool with `subagent_type: <name>`.

---

## Default agents (3)

| Agent | Model | Use for |
|---|---|---|
| `software-architect` | `opus` | High-level architectural decisions, SOLID / DRY / KISS / YAGNI, design patterns, code-smell detection, refactoring guidance |
| `build-debugger` | `inherit` | Diagnosing build failures, configuration errors, dependency issues |
| `test-automation` | `inherit` | Writing tests, designing test strategy, debugging flaky tests |

## Optional agents

| Agent | Model | Use for |
|---|---|---|
| `optional/llm-ai-specialist` | `inherit` | Maintaining Claude Code infra (agents, skills, hooks) for this project |

Move an optional agent to the default `agents/` folder to enable.

---

## Adding a new agent

1. Copy `_template.md` to `<agent-name>.md`
2. Fill in frontmatter (`name`, `description`, `model`, `tools`)
3. Write the system prompt body
4. Add an entry to this README
5. (Optional) Add a one-line dispatch tip to `CLAUDE.md` if the agent is high-frequency

---

## Model selection

- `opus` — architectural decisions, complex multi-system reasoning
- `sonnet` — most implementation work
- `haiku` — simple content generation, template filling
- `inherit` — tracks the session's active model (recommended default)

---

## Tool minimalism

Only list `tools:` that the agent actually needs. Over-permissioning is a quality signal — a security-reviewer agent with `Write` access is a red flag.

Typical minimums:
- Analysis-only agent: `Read, Grep, Glob`
- Code-modification agent: `Read, Edit, Write, Grep, Glob`
- Build agent: add `Bash`
- Orchestrator agent: add `Agent`

---

## Common workflows

| Task | Agents involved |
|---|---|
| Design a new feature | `/design-feature` skill → `software-architect` review → specialist implements |
| Multi-perspective review | `/design-review` skill (dispatches all three in parallel) |
| Fix a build error | `/fix-build-error` or `/build` skill → `build-debugger` |
| Add tests | `test-automation` |
