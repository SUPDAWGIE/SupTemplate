# Agent roster — [PROJECT_NAME]

Specialized subagents dispatched via the `Agent` tool (`subagent_type: <name>`). This template ships
**6 generic, domain-agnostic agents**: three coding specialists, one infrastructure specialist, and
two clean-context design adversaries. Everything project-specific is intentionally left out — add your
own domain specialists as the project grows (see below).

## The 6 generic agents

| Agent | When to dispatch | Model |
|---|---|---|
| `software-architect` | High-level architectural decisions — SOLID / DRY / KISS / YAGNI, design patterns, code-smell detection, module boundaries, refactoring guidance. Has the `Agent` tool, so it can orchestrate multi-domain reviews. | `opus` |
| `build-debugger` | Diagnosing build failures — compiler / linker / dependency / config / toolchain errors. Isolates the first error, classifies it, proposes the minimal fix. Tune for `[PRIMARY_LANGUAGE]`. | `inherit` |
| `test-automation` | Writing tests, designing test strategy, debugging flaky tests, improving coverage. Reads project conventions from `.claude/rules/tests.md`. | `inherit` |
| `llm-ai-specialist` | Claude Code infrastructure work — creating / improving agent files, writing skills, configuring hooks, optimizing prompts, managing knowledge infrastructure. | `inherit` |
| `design-clarifier` | Clean-context adversary dispatched by the design skills. **Mode A:** ambiguity hunt over a written `design.md`. **Mode B:** failure-mode hunt over a raw idea. Read-only; surfaces problems, does not resolve them. | `opus` |
| `design-critic` | Clean-context coherence critic dispatched by `/sup-design-review` after a clarify pass. Probes a draft for cross-section drift, coherence damage from edits, structural gaps, and invariant leaks (the F1–F6 pass). Read-only. | `opus` |

**Model rationale.** `software-architect`, `design-clarifier`, and `design-critic` are pinned to
`opus` — high-stakes reasoning that must not silently drop to a cheaper tier. The rest use `inherit`
so they track the session's active model. See `.claude/agents/README.md` for the model-selection guide.

## Design-flow wiring

The two adversaries are not invoked directly by the user — the design skills dispatch them:

- **`/sup-design-feature`** runs the clarify pass (`design-clarifier`) inline while authoring the doc.
- **`/sup-design-review`** dispatches reviewers in parallel (`software-architect`, `test-automation`, and
  `design-critic`), then synthesizes a unified verdict.

The ambiguity taxonomy the clarifier sweeps lives in
[`.claude/docs/ambiguity-checks.md`](../docs/ambiguity-checks.md); the end-to-end pipeline is described
in [`.claude/docs/development-workflow.md`](../docs/development-workflow.md).

---

## Adding domain specialists

This template is deliberately domain-agnostic. A downstream project adds its own specialists — a
`payments-specialist`, a `frontend-widget-expert`, a `data-pipeline-engineer`, whatever the domain
needs. To add one:

1. **Copy the template.** `cp _template.md <agent-name>.md`.
2. **Pick a model.** `inherit` for most; `opus` only for architecture-grade reasoning or
   high-stakes adversaries; `sonnet` / `haiku` to cap cost on a narrow, mechanical agent.
3. **Scope the `description` as a trigger.** The description is what the orchestrator reads when
   deciding whether to dispatch this agent — write it as one search-friendly sentence naming the
   situations and phrasings that should route here, not a summary of the agent's process.
4. **List minimal `tools`.** Only what the role needs (analysis-only → `Read, Grep, Glob`;
   code-modification → add `Edit, Write`; build/test → add `Bash`; orchestrator → add `Agent`).
   Over-permissioning is a quality signal.
5. **Register it.** Add a row to this table and to `.claude/agents/README.md`; add a one-line dispatch
   tip to `CLAUDE.md` if the agent is high-frequency.
6. **Park it in `optional/` first** if it's experimental — move it up to `.claude/agents/` to enable.

Prefer evolving the existing set over adding new agents. A new agent is justified when a distinct
persona + tool set + model tier genuinely differs from every agent already on the roster.
