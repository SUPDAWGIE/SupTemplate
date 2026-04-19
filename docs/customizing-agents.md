# Customizing agents

Agents are specialized personas Claude can adopt for specific tasks. Each lives in `.claude/agents/<name>.md` with YAML frontmatter + a system-prompt body.

---

## Anatomy

```yaml
---
name: agent-name
description: "One-line description — searchable keywords, primary use cases"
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
| `description` | Shown to the orchestrator when deciding whether to dispatch | 1 sentence, search-friendly |
| `model` | Which model runs this agent | `inherit` (default), `opus`, `sonnet`, `haiku` |
| `tools` | Whitelist of allowed tools | comma-separated list, or omit to inherit everything |

### Model selection

- `inherit` — tracks the session's active model. Best default.
- `opus` — architectural decisions, multi-system reasoning
- `sonnet` — most implementation work
- `haiku` — trivial content generation, fill-in-the-blanks

Use `opus` sparingly. It's expensive, and the session can already be on `opus` via `inherit`.

### Tool minimalism

List only what the agent actually needs.

- Review-only agent: `Read, Grep, Glob`
- Code-writer: `Read, Edit, Write, Grep, Glob`
- Build / test runner: add `Bash`
- Orchestrator: add `Agent`

Over-permissioning is a quality signal. A security-review agent with `Write` is suspicious.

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
Build output cascades. The first error is root cause; rest are consequences.

❌ Don't: paste the whole log and commentate
✅ Do: "First error: src/auth.ts:42 — <message>"
```

### 4. Define response style

```markdown
## Response style

- Cite file:line always
- Show the error, classify it, propose the fix
- Confirm by re-running; don't declare victory from diff alone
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
- **`/build` skill**: captures build output with parsing
```

---

## Adding a new agent

1. Copy `.claude/agents/_template.md` to `.claude/agents/<your-name>.md`
2. Fill in frontmatter + body
3. Add a row to `.claude/agents/README.md`
4. (Optional) Reference from `CLAUDE.md` if high-frequency

Test by dispatching:

```
Use the <your-name> agent to [some test task].
```

Claude should invoke the agent (or explain why the task doesn't fit its scope — useful feedback).

---

## Promoting an optional agent

Move from `.claude/agents/optional/` to `.claude/agents/`:

```bash
mv .claude/agents/optional/<name>.md .claude/agents/<name>.md
```

Update `.claude/agents/README.md` to move the row from the Optional table to Default.

---

## Anti-patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| Wall of text | Low signal | Tables, bullets |
| Vague instructions | Inconsistent output | Specific examples |
| Missing gotchas | Repeated mistakes | Document critical issues |
| No file references | Lost context | Add "Key files" section |
| Over-documentation | Token waste | Concise, link to wiki |
| Wrong model | Cost vs quality | `inherit` most of the time |
| Tools bloat | Security posture | Least privilege |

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
- `.claude/agents/README.md` — full registry
- [customizing-skills.md](customizing-skills.md) — for skills (the other customization surface)
