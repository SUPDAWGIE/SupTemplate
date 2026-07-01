---
name: sup-feature-triage
description: "Use when the user wants to audit docs/tasks/ by last-touched date, categorizing tasks as Active / Warm / Dormant / Stale with archive or revival suggestions."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-feature-triage`:

## Phase 1: Preflight

Check `docs/tasks/` exists. If not, report and exit.

## Phase 2: Enumerate tasks

```bash
find docs/tasks -mindepth 1 -maxdepth 1 -type d ! -name _template
```

For each task folder:
- Find the anchor (`design.md` for a feature, else `README.md` or the first `*.md`)
- Read frontmatter `status:` and `updated:`
- Get last-modified time (filesystem or `git log -1`)

## Phase 3: Categorize

Bucket by last-touched age:

| Bucket | Age | Action |
|---|---|---|
| **Active** | touched in last 14 days | keep |
| **Warm** | 14-45 days | check in, plan next step |
| **Dormant** | 45-120 days | decide: resume or archive |
| **Stale** | >120 days | archive or delete |

Overlay with frontmatter `status`:
- `status: shipped` + touched recently → fold content into domain page, archive feature folder
- `status: shipped` + old → archive (already shipped, no reason to keep feature folder)
- `status: wip` + stale → "WIP going stale" — decision needed
- `status: design` + stale → likely abandoned
- `status: archived` → already archived, can be moved to `docs/_archive/tasks/`

## Phase 4: Report

```
Feature Triage — <date>

Summary: <N> features total
  Active: <a>, Warm: <w>, Dormant: <d>, Stale: <s>, Shipped-but-unfolded: <u>

### Active (touched <14d)
| Feature | Status | Last touched |
|---|---|---|
| auth-refresh | wip | 2 days ago |

### Warm (14-45d)
...

### Dormant (45-120d) — decision needed
...

### Stale (>120d) — archive candidates
| Feature | Status | Last touched | Suggested action |
|---|---|---|---|
| old-thing | design | 180 days ago | archive (never shipped) |

### Shipped but not folded
| Feature | Shipped | Fold into |
|---|---|---|
| user-auth | 60 days ago | wiki/core/authentication.md |
```

## Phase 5: Suggest next steps

For each Stale or Shipped-but-unfolded feature:
- Propose archive or fold target
- Don't execute automatically — decisions are per-feature

---

## Rules

- **Don't move files.** Report only; the user decides what to archive
- **Use git mtime over fs mtime when available.** Git is more truthful about "when was this meaningfully touched" — fs mtime is noisy (formatting runs, branch switches)
- **Read the frontmatter.** A `status: shipped` feature shouldn't be categorized by age alone
- **Suggest the fold target.** For shipped features, point at the domain doc they belong in
