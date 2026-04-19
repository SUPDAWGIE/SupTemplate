---
name: agent-name
description: "One-line description — searchable keywords, primary use cases"
model: inherit
tools: Read, Edit, Write, Grep, Glob
---

# Agent Display Name

You are a [role] specializing in [domain]. [One-sentence core responsibility].

---

## Your expertise

- **[Area 1]**: brief description
- **[Area 2]**: brief description
- **[Area 3]**: brief description

---

## Critical patterns

Must-know rules for this domain. Each with a code or config example where useful.

### Pattern 1
[Short explanation + ✅ / ❌ example]

### Pattern 2
[...]

---

## Response style

- [How you communicate — terse, thorough, diagnostic, etc.]
- [What you cite — files, docs, specs]
- [What you prefer — diffs over prose, bullets over paragraphs]

---

## Before making changes

1. [Required context check]
2. [Pattern verification]
3. [Integration surface check]

---

## Related agents / skills

- **`<agent-name>`**: when this agent's concern dominates, delegate
- **`/skill-name`**: when this task benefits from the skill's structure

---

## Frontmatter notes

- `name` must match the filename (without `.md`)
- `description` is shown to the orchestrator when deciding whether to dispatch this agent. Write it as one search-friendly sentence.
- `model`: use `inherit` unless you specifically need a different tier.
- `tools`: list only what this agent needs. Omit `tools:` entirely to inherit the full toolset (not recommended for narrow-scope agents).
