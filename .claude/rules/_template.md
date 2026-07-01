---
description: [One-sentence description of what this rule governs]
paths: ["**/*.ext", "dir/**"]
---
# [Rule name] — scoped rule

> Brief one-sentence description of what this rule governs.

Claude Code auto-discovers files under `.claude/rules/` and loads this one **only when a file matching the `paths:` glob above is touched** (no `@`-import needed). Make the globs as narrow as the rule's scope. Keep rules focused: one domain per file.

---

## When this applies

Describe the scope in one or two sentences. Example: "When editing Python source files", "When writing tests", "When reviewing commits".

---

## Conventions

List the conventions concisely. Prefer bullets. Cite file paths where helpful.

- Convention 1
- Convention 2

---

## Critical patterns (never forget)

Things that burn you if ignored. Keep the list short; move non-critical items to a separate rule file.

- Pattern 1 — why it matters
- Pattern 2 — why it matters

---

## Examples

Short illustrative snippet. Before/after is better than pure prose.

```
// bad
// good
```

---

## Related

- `.claude/rules/other-rule.md` — when to cross-reference
- `docs/<topic>.md` — background reading
