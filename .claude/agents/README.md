# Agents

Specialized subagents for [PROJECT_NAME]. Dispatch via the `Agent` tool with `subagent_type: <name>`.
The full roster table lives in [`_index.md`](_index.md); this README covers how to author and register
one.

---

## The 6 generic agents

| Agent | Model | Use for |
|---|---|---|
| `software-architect` | `opus` | High-level architectural decisions, SOLID / DRY / KISS / YAGNI, design patterns, code-smell detection, refactoring guidance |
| `build-debugger` | `inherit` | Diagnosing build failures, configuration errors, dependency issues |
| `test-automation` | `inherit` | Writing tests, designing test strategy, debugging flaky tests |
| `llm-ai-specialist` | `inherit` | Maintaining Claude Code infra (agents, skills, hooks, prompts) for this project |
| `design-clarifier` | `opus` | Clean-context adversary — ambiguity hunt over a design doc (Mode A) or failure-mode hunt over a raw idea (Mode B). Read-only |
| `design-critic` | `opus` | Clean-context coherence critic — cross-section drift, edit damage, structural gaps, invariant leaks. Read-only |

These are all **domain-agnostic**. This template ships no project-specific specialists on purpose —
add your own (see below).

---

## `optional/`

Experimental or not-yet-enabled agents live in `optional/`. Move a file up to `.claude/agents/` to
enable it. The folder ships empty in the template.

---

## Adding a new agent

1. Copy `_template.md` to `<agent-name>.md`
2. Fill in frontmatter (`name`, `description`, `model`, `tools`)
3. Write the body: Responsibility, Context, Deliverable, Unique constraints (see `_template.md`)
4. Add a row to `_index.md` **and** this README
5. (Optional) Add a one-line dispatch tip to `CLAUDE.md` if the agent is high-frequency

The `description` is a **trigger**: write it as one search-friendly sentence naming the situations that
should route to this agent, not a summary of its process.

---

## Model selection

- **`inherit` is the default**: the agent tracks the session's active model.
- **Pin a tier alias** (`opus`, `sonnet`, `haiku`) only for an explicit owner choice or a measured
  quality / cost need, e.g. a high-stakes adversary that must not silently drop tier. Never embed a
  concrete model ID.
- `model:` is Claude Code metadata; other clients (see `AGENTS.md`) configure models in their own
  adapters.
- When a skill or session delegates, it picks the model per unit by capability: a lower-cost capable
  model for bounded work with clear acceptance criteria, a stronger one for ambiguity, hard
  diagnosis or high-risk review. `crew: light | standard | heavy` is workload intent, not a model pin.

---

## Tool minimalism

Only list `tools:` that the agent actually needs. Over-permissioning is a quality signal — a
review-only agent with `Write` access is a red flag.

Typical minimums:
- Analysis / review-only agent: `Read, Grep, Glob`
- Code-modification agent: `Read, Edit, Write, Grep, Glob`
- Build / test agent: add `Bash`
- Orchestrator agent: add `Agent`

---

## Common workflows

| Task | Agents / skills involved |
|---|---|
| Route a rough idea | `/sup-spec` skill → the right design path |
| Design a new feature | `/sup-design-feature` skill (runs `design-clarifier` inline) → specialist implements |
| Independent design review | `/sup-design-review` skill (selects reviewers for the design's actual risks; no minimum panel) |
| Fix a build error | `/sup-build` skill → `build-debugger` |
| Add tests | `test-automation` (or the `/sup-test` skill to run the suite) |
| Evolve `.claude/` scaffolding | `llm-ai-specialist` |
