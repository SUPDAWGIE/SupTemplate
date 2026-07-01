# Writing rules

Rules are scoped coding-standard docs that Claude Code **auto-loads by path**. One rule file per domain, at `.claude/rules/<name>.md`.

---

## How rules load (the important bit)

Claude Code auto-discovers every file under `.claude/rules/` on session start and reads its `paths:` frontmatter. A rule loads **only when you touch a file matching its `paths:` glob** — nothing else. There is **no `@`-import**, and you do **not** list rules in `CLAUDE.md`. The `paths:` frontmatter IS the loading mechanism.

```yaml
---
description: TypeScript conventions for [PROJECT_NAME]
paths: ["src/**/*.ts", "src/**/*.tsx"]
---
```

Touch a `.ts` file → this rule loads. Touch a `.md` file → it doesn't. Make the globs as narrow as the rule's scope.

### The always-on exception

Rules that must hold on **every** change — even when no path-scoped rule matches (e.g. an edit to a file no rule targets) — do not belong in a `paths:`-scoped rule. They live in `.claude/critical-rules.txt`, which loads every session and is printed by the session-start hook. Keep that file to 3-8 genuine invariants.

---

## Anatomy

Start from `.claude/rules/_template.md`:

```markdown
---
description: [One-sentence description of what this rule governs]
paths: ["**/*.ext", "dir/**"]
---
# [Rule name] — scoped rule

> Brief one-sentence description of what this rule governs.

## When this applies

Describe the scope in one or two sentences.

## Conventions

- Convention 1
- Convention 2

## Critical patterns (never forget)

- Pattern 1 — why it matters
- Pattern 2 — why it matters

## Examples

```
// bad
// good
```

## Related

- `.claude/rules/other-rule.md`
- `docs/<topic>.md`
```

---

## What belongs in a rule

Rules enforce **conventions** and **critical patterns**. They are not tutorials.

**Good rule content:**

- Naming conventions ("classes use PascalCase, functions use camelCase")
- Required patterns ("every DB write goes through `src/db/ops.ts`")
- Forbidden patterns ("never use `any` in TypeScript")
- Gotchas that burn you ("`JSON.parse` on untrusted input must be in try/catch")

**Not in rules:**

- Tutorials ("Here's how to write a REST handler…") — that's `wiki/`
- History ("In 2024 we migrated from X to Y…") — that's the commit log or an ADR
- Running state ("currently working on feature X") — that's `production/session-state/active.md`

---

## Scoping via `paths:`

Scope is expressed entirely in the `paths:` glob — never via filename or a global load. Some patterns:

```yaml
paths: ["**/*.py"]                     # a language
paths: ["src/api/**", "src/routes/**"] # a subsystem
paths: ["**/*.test.ts", "tests/**"]    # tests only
paths: ["docs/**/*.md", "wiki/**/*.md"] # documentation
```

If a rule needs to apply everywhere, that's a signal it's an invariant — put it in `.claude/critical-rules.txt`, not a `paths: ["**/*"]` rule.

---

## Size and tone

- **Short.** A scoped rule only loads when relevant, but every line still costs tokens when it does.
- **Declarative.** "X must do Y" beats "We've been thinking about whether maybe X should do Y".
- **Example-driven.** A good-vs-bad snippet beats a paragraph.

Aim for <100 lines per rule file. If a rule is longer, it's probably two rules.

---

## Adding a new rule

1. Copy `.claude/rules/_template.md` to `.claude/rules/<name>.md`
2. Set the `paths:` glob to the files it should govern
3. Fill in the sections
4. Open a matching file in a new session and confirm the rule loads (Claude Code prints `Loaded .claude/rules/<name>.md`)

No `CLAUDE.md` edit is required — discovery is automatic.

---

## Rules that ship with the template

- `.claude/rules/docs.md` — wiki / documentation conventions (`paths:` `wiki/**`, `docs/**`)
- `.claude/rules/repo-layout.md` — where scripts / tools / docs live
- `.claude/rules/tests.md` — test discipline (framework-agnostic)
- `.claude/rules/commits.md` — commit style
- `.claude/rules/build.md` — build + test commands (you filled this during init)
- `.claude/rules/code-standards.md` — general code conventions
- `.claude/rules/_template.md` — the scaffold to copy

Customize these first before writing new ones.

---

## Common traps

| Trap | Fix |
|---|---|
| Expecting a rule to load without a matching `paths:` glob | Check the glob targets the file you're editing |
| Trying to `@`-import a rule from `CLAUDE.md` | Not needed — discovery is by `paths:` |
| Putting an always-on invariant in a scoped rule | Move it to `.claude/critical-rules.txt` |
| Rule is a tutorial | Move to `wiki/` |
| Rule duplicates another rule | Consolidate; rules should not overlap |
| Rule has no examples | Add good/bad snippets |
| Rule refers to code that no longer exists | Update or delete |
| Rule says "we should consider…" | Rules are assertions, not proposals; decide and commit |

---

## Related

- `.claude/rules/_template.md` — scaffold (note the `paths:` frontmatter)
- `.claude/critical-rules.txt` — the always-on invariants (the exception to path-scoping)
- [customizing-agents.md](customizing-agents.md), [customizing-skills.md](customizing-skills.md) — other customization surfaces
