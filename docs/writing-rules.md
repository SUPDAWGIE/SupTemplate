# Writing rules

Rules are scoped coding-standard docs that Claude auto-loads via `@`-import from `CLAUDE.md`. One rule file per domain.

---

## Why rules?

- Claude respects them on every session without you needing to re-explain
- Team-wide consistency — everyone's Claude sessions follow the same conventions
- Git-tracked, versioned, reviewable like any other doc

---

## Anatomy

`.claude/rules/<name>.md`:

```markdown
# [Rule name] — scoped rule

> Brief one-sentence description.

---

## When this applies

When to trigger (file type, context).

---

## Conventions

- Convention 1
- Convention 2

---

## Critical patterns (never forget)

- Pattern 1 — why it matters
- Pattern 2 — why it matters

---

## Examples

```
// bad
// good
```

---

## Related

- `@.claude/rules/other-rule.md`
- `docs/<topic>.md`
```

---

## `@`-import

To make Claude load a rule, add it to `CLAUDE.md`:

```markdown
@.claude/rules/docs.md
@.claude/rules/tests.md
@.claude/rules/my-new-rule.md
```

The imports cascade — each listed rule is loaded on every session.

---

## What belongs in a rule

Rules enforce **conventions** and **critical patterns**. They are not tutorials.

**Good rule content:**
- Naming conventions ("classes use PascalCase, functions use camelCase")
- Required patterns ("every DB write goes through `src/db/ops.ts`")
- Forbidden patterns ("never use `any` in TypeScript")
- Gotchas that burn you ("JSON.parse on untrusted input must be in try/catch")

**Not in rules:**
- Tutorials ("Here's how to write a REST handler...") — that's `wiki/`
- History ("In 2024 we migrated from X to Y...") — that's commit log or ADR
- Running-state ("currently working on feature X") — that's `production/session-state/active.md`

---

## Scoping

Rules are loaded globally. If you want a rule to apply only to specific files, include the scope IN the rule:

```markdown
# TypeScript conventions

This rule applies to `.ts` / `.tsx` files.

...
```

Claude then only applies it when relevant. Don't try to scope via filename — the `@`-import loads everything listed.

---

## Size and tone

- **Short.** Rules are loaded every session; every line costs tokens.
- **Declarative.** "X must do Y" beats "We've been thinking about whether maybe X should do Y".
- **Example-driven.** A good-vs-bad snippet beats a paragraph.

Aim for <100 lines per rule file. If a rule is longer, it's probably two rules.

---

## Adding a new rule

1. Copy `.claude/rules/_template.md` to `.claude/rules/<name>.md`
2. Fill in the sections
3. Add `@.claude/rules/<name>.md` to `CLAUDE.md`
4. Start a new Claude session to pick up the change

---

## Examples that ship with the template

- `.claude/rules/docs.md` — wiki / documentation conventions
- `.claude/rules/tests.md` — test discipline (framework-agnostic)
- `.claude/rules/commits.md` — commit style
- `.claude/rules/build.md` — placeholder for project build / test commands

Customize these first before writing new ones.

---

## Common traps

| Trap | Fix |
|---|---|
| Rule is a tutorial | Move to `wiki/` |
| Rule duplicates another rule | Consolidate; rules should not overlap |
| Rule has no examples | Add good/bad snippets |
| Rule refers to code that no longer exists | Update or delete |
| Rule says "we should consider..." | Rules are assertions, not proposals; decide and commit |

---

## Related

- `.claude/rules/_template.md` — scaffold
- `CLAUDE.md` — the `@`-import chain
- [customizing-agents.md](customizing-agents.md), [customizing-skills.md](customizing-skills.md) — other customization surfaces
