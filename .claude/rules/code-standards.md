---
description: Coding standards for [PROJECT_NAME] - applies when editing source files
paths: ["**/*.{ts,tsx,js,jsx,py,go,rs,java,rb,c,cc,cpp,h,hpp,cs}"]
---
# Coding Standards

Customize for [PRIMARY_LANGUAGE]. This is a language-agnostic skeleton; fill in the concrete conventions and idioms your project uses, then narrow the `paths:` glob above to the file types you actually ship.

## Naming conventions

- Pick ONE casing convention per identifier kind (types, functions, constants, files) and apply it consistently. Document the choices here.
- If your project uses an identifier prefix for its own symbols to distinguish them from framework/library code, use `[CLASS_PREFIX]` (e.g. a module or vendor prefix on public types). Leave empty if you don't prefix.
- Name things for what they do, not for the task that introduced them. Reusable code is named by capability, not by the triggering instance.

## No magic values (CRITICAL)

**Never hardcode magic constants** (colors, sizes, thresholds, URLs, timeouts, feature limits) inline in code. Route every such value through a **named constant, config file, or design-system/theme asset**:

- One source of truth per value. Changing it should be a one-line edit, not a hunt across the codebase.
- Configuration and tunable values live in config/data, not scattered literals.
- UI/visual constants route through a design-system token or style asset, never inline literals.

```
// BAD: magic literals inline
if (retries > 5) { ... }
element.style.color = "#3b82f6";

// GOOD: named, single-source constants
if (retries > MAX_RETRIES) { ... }
element.style.color = theme.colors.accent;
```

Acceptable inline values: genuinely dynamic runtime layout, data-driven mappings already authored elsewhere, and animation parameters.

## File size

A source file over the project's size limit does not grow without a note naming the extraction it
defers. Pick the limit once (for example 600 to 1500 lines, by language) and write it here. If files are
already over it, freeze today's counts in a baseline that may shrink and never grow, so the rule applies
from the next edit without a big-bang refactor.

## Temporary switches

A compile-time or environment switch that changes what ships has ONE definition, in one shared place. A
temporary one names its owner and an expiry date beside that definition. Tuning values belong in data,
not in a switch.

## Logging

- Log through a **named category/logger**, not raw `print`/`console.log` in shipping code.
- Use the project log-category prefix `[LOG_CATEGORY_PREFIX]` (e.g. `[LOG_CATEGORY_PREFIX]Auth`, `[LOG_CATEGORY_PREFIX]Network`) so logs are filterable by subsystem.
- Choose the right level (debug/info/warn/error). Do not ship noisy debug logging on hot paths.

## Test code location

Test code lives ONLY in the project's test tree, never mixed into shipping/production source. See `.claude/rules/tests.md` for the location convention. Mixing test helpers into production code can break optimized/release builds.

## Comments: explain WHY, not which TICKET / PHASE

**Do NOT reference internal tracking codes in code comments or log messages.** They make sense in the moment but are noise to anyone reading the code later. The technical substance survives without them; the tracking codes do not.

Forbidden in code comments and log strings:

- `Phase \d+[a-z]?` (e.g. `Phase 14k`, `Phase 17a`). Never.
- `CR-\d+` / `HI-\d+` / `P0-\d+` / `R\d+` - review-tracking shorthand.
- `(YYYY-MM-DD code review)` parentheticals.

```
// BAD: tracking-code noise
// Phase 14k: route config through the settings object.
// CR-1 BLOCKER: evaluate against the new validation array.

// GOOD: WHY-comments that stand on their own
// Route config through the settings object so callers change it in one place.
// Evaluate against the new validation array - the legacy path short-circuits
// before reaching this point if either check fails.
```

If a comment is PURELY a tracking reference with no substance, delete the whole line. Git history and the working docs under `docs/` preserve chronological context; the code does not.
