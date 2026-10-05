---
name: sup-tech-debt
description: "Use when the user wants technical debt scanned, categorized, and prioritized, including TODO/FIXME/HACK markers, with repayment recommendations."
argument-hint: "[optional: path or glob, default: src/]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-tech-debt [scope]`:

## Phase 1: Determine scope

- No arg: scan conventional source folders (`src/`, `source/`, `lib/`, `app/`) — whichever exists
- Arg provided: scan that path/glob

If no source directory is identifiable, ask for the path.

## Phase 2: Scan

```bash
grep -rn -E '(TODO|FIXME|HACK|XXX|@deprecated|@todo)' <scope>
```

Also check for:
- Functions >50 lines (hard to test, often a smell)
- Files >500 lines (possible god-class)
- Magic numbers (literal values in code without named constant)
- Commented-out code blocks (should be deleted — git history preserves)

## Phase 3: Categorize

Each finding goes into one of:

| Category | Description | Priority signal |
|---|---|---|
| **Bug risk** | Known bug, potentially exploitable | High |
| **Maintenance burden** | Hard to change, hard to test | Med-High |
| **Performance** | Known slow path, unbounded resource use | Context-dependent |
| **Dead code** | Commented-out, unused, legacy | Low (but easy) |
| **Documentation gap** | Code works, docs lie or missing | Low-Med |
| **Style** | Naming, formatting, convention | Low |

## Phase 4: Prioritize

Score each item on:
- **Impact**: if unaddressed, what breaks? (1-5)
- **Effort**: time to fix (1-5)
- **Blast radius**: how many consumers affected? (1-5)

Priority = Impact × BlastRadius / Effort (roughly).

Present as a table sorted by priority, top 10 items.

## Phase 5: Report

```
## Tech-Debt Scan: <scope>  (<date>)

Totals:
  TODO: <n>    FIXME: <n>    HACK: <n>    deprecated: <n>
  Large functions (>50 lines): <n>
  Large files (>500 lines): <n>

### Top 10 items by priority

| # | Priority | Location | Marker | Description | Est. effort |
|---|---|---|---|---|---|
| 1 | HIGH | src/auth.ts:42 | FIXME | "token parsing is broken for edge case X" | ~2h |
| 2 | …
```

## Phase 6: Optional — file a debt register

If `wiki/meta/tech-debt-register.md` exists, append this scan's top items (deduplicated against existing entries).

If not, offer to create one.

---

## Rules

- **Don't fix in this skill.** The skill scans and reports. Use `/sup-commit` or the agent of choice to fix
- **Don't delete markers blindly.** A 3-year-old TODO might be documentation of a known limitation, not debt
- **Quantify where possible.** "Slow" is unhelpful; "loops 10k times per request" is actionable
- **Dedupe across files.** If the same HACK pattern shows up in 5 files, that's one debt item with 5 sites, not 5 items
- **Track over time.** Run weekly or per-release. Trend matters more than snapshot
