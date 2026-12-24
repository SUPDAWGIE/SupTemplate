---
description: Documentation standards for [PROJECT_NAME] - applies when editing wiki pages and docs
paths: ["wiki/**/*.md", "docs/**/*.md"]
---
# Documentation Standards

Two homes for written content, and the split matters:

- `wiki/` is the **durable knowledge base**: evergreen system docs, domain pages, concepts. What an outside reader needs to understand how the project works.
- `docs/` holds **working docs, task-first**: feature specs, handoffs, decision records, reviews, plans, findings, audits. Session output that should be version-controlled but is NOT durable system knowledge.
- `production/` (if you use it) is gitignored, so it is never a home for anything that must travel with the repo.

Full boundary in `.claude/rules/repo-layout.md`.

## Working docs vs durable knowledge (wiki/ vs docs/)

- **Stays in `wiki/`:** system and domain docs, and `concepts/` (durable, evergreen knowledge).
- **Goes to `docs/` (committed, NOT `wiki/`):** feature `design.md` specs, handoffs, decision docs, design and code reviews, bug fix-plans, and misc plans, findings, audits, or trackers.

### docs/ is task-first (one folder per task)

`docs/` is organized by TASK, not by document type. Every task gets ONE folder holding ALL its docs:

- **Every task** -> `docs/tasks/<name>/`: one folder holding all of that task's docs (handoffs / reviews / plans / findings together). A **feature** task (`type: feature`) is anchored by its `design.md`; **any other** task (audit, cleanup, infra pass, tooling) by a short `README.md` so a paused folder does not read as live work. Feature-vs-non-feature is the anchor doc's `type:` field, NOT a different folder.
- **Standing decision** owned by no single task -> where it is ENFORCED (a `.claude/rules/*.md`, `CLAUDE.md`, or the `wiki/` page it governs), not a separate decisions pile. A decision OWNED by a task lives in that task's folder.
- **Multi-facet program** (a long initiative pursued across many sessions) -> ONE folder grouping its facets (`docs/tasks/<program>/<facet>/`), not flat siblings.
- **Closed work archives, it does not linger.** When a task/program ships and its durable content is folded to `wiki/`, `git mv` its folder to `docs/_archive/tasks/` (frozen, excluded from the active catalog), so `docs/tasks/` shows only in-flight work. Leaving done folders in the live set is the documented failure mode this rule exists to prevent.

Drop the redundant `<task-slug>-` prefix from filenames inside the folder (the folder already names the task).

## Frontmatter

Every `.md` page carries YAML frontmatter:

```yaml
---
type: system | feature | concept | index | meta | entity
status: active | design | wip | shipped | paused | archived | evergreen
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [domain, ...]
---
```

`status: paused` means a design/wip dir that is idle with no active intent (relabel a long-idle `design`/`wip` so it stops reading as a live queue; reversible). `status: archived` plus a move to `wiki/_archive/` is for closed/shipped work.

`docs/` working docs may skip frontmatter if they are human-facing prose, not wiki-indexable.

## Page length

Match a page's length to what its subject needs: cover the substance, but no filler sections,
redundant summaries or boilerplate. A page that says the same thing at two altitudes is one page too
long. Prefer one worked example over three paraphrases, and a link over a copied passage: cross-linking
is the knowledge base's compression. Omit template sections that hold nothing task-specific.

## Reader-first maintenance

- Put the current working entry and the accepted result first. Keep history, hashes and execution logs
  reachable, but do not make a reader walk through them before ordinary work.
- When a task yields a reusable, verified lesson, fold a short actionable rule or check into its
  existing owning guide and link the evidence. One failed attempt does not establish a universal rule.
- Add a folder or document only when it has independent content and a concrete use. Fold a short
  explanation into an existing owner instead of building empty categories.

## Claims and citations

- A number or mechanism claim says how it was obtained: **measured** (by what, when), **inherited**
  (from where) or **inferred**. An estimate is labelled as one.
- Cite code by file plus symbol or an exact greppable string. A `path:line` citation goes stale with
  the next edit (a citation into a file the current task is editing is stale by construction); use it
  only for rarely-changing files, and say what revision it was read at.
- When correcting a claim, grep a distinctive phrase of the wrong statement across `wiki/`, `docs/`
  and `.claude/` and fix every copy; a durable page left stale beside a fixed working doc launders
  the wrong claim.

## Wikilinks

If you use the `claude-obsidian` plugin, intra-vault links use `[[Page Name]]` syntax:

- Same folder: `[[page-name]]`
- Other folder: `[[folder/page-name]]`
- Display text: `[[folder/page|Display Text]]`

Prefer flat filenames; avoid unnecessary path prefixes in wikilinks. Without the plugin, use standard Markdown links: `[Display text](./path/to/file.md)`.

## Folders

Define your project's wiki domains here. `wiki/` is organized by domain: one folder per area of the system, each with an `_index.md` orientation page. Add domain folders as your project needs them and document each in `wiki/index.md`. Common starting points:

| Folder | Contents |
|---|---|
| `core/` | foundational systems |
| `<domain>/` | one folder per subsystem or feature area |
| `debug/` | postmortems, crash analyses, bug investigations |
| `concepts/` | reusable patterns and gotchas |

Replace this table with your project's actual domain map once it stabilizes.

## Immutable rules

- **`hot.md`** (optional) is overwritten each session; treat as ephemeral cache, never append.
- **`log.md`** is append-only, newest entries at top.
- **`ideas.md`** and **`known-issues.md`** are parking lists: one bullet per item with its source, and an
  item leaves the page when a task takes it. Nothing on them is planned or approved.
- **`.raw/`** (if you use it) is an immutable source mirror. Never edit.
- **BOM preservation:** don't strip BOM from markdown files that have one. When writing programmatically, prefer `Edit` over `Write` to preserve encoding.

## Feature doc lifecycle

Feature `design.md` specs live in `docs/tasks/<name>/`, NOT in the wiki: a design doc is WIP scaffolding until it ships, at which point its durable content folds into a wiki domain page.

1. Create `docs/tasks/<name>/design.md` with `status: design`.
2. Implementation starts: update frontmatter `status: wip`. All of the feature's working docs (handoffs, reviews, plans, findings) live alongside the `design.md` in the same folder.
3. Feature ships: fold the durable content into the relevant wiki domain page. Set the design's `status: shipped`. The `docs/tasks/<name>/` folder stays as the working record, or is removed in one `rm` (git history preserves it).

## Index discipline

- Every domain has a `_index.md` orientation page.
- `wiki/index.md` is the master catalog: update when adding or removing a page.
- `docs/tasks/README.md` (optional) tracks feature/task status tables.

## Plugin integration (optional)

If the `claude-obsidian` plugin is enabled:

- `ingest [source]` - process a `.raw/` file into wiki pages
- `query: [question]` - answer from the wiki graph
- `lint the wiki` - orphan + dead-link + stale-claim health check
- `/save` - file the current conversation as a wiki note
- `/canvas` - add to the visual canvas layer

Without the plugin, `wiki/` is plain Markdown you edit by hand.
