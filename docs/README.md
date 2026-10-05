# docs/

Working docs, organized **task-first**. `docs/` holds transient session output (feature designs,
handoffs, reviews, plans, findings, audits). The `wiki/` holds DURABLE knowledge; `production/` is
gitignored. See [`.claude/rules/docs.md`](../.claude/rules/docs.md) for the wiki-vs-docs split.

> New to this template? The usage guides moved to [`docs/guide/`](guide/). This file is the rule the
> guides describe, and it governs YOUR project's working docs going forward.

## The rule: one folder per task

`docs/` is organized by TASK, not by document type. Every task gets ONE folder holding ALL of its docs:

- **Every task** -> `docs/tasks/<name>/`: one folder with all of that task's docs together
  (handoffs, reviews, plans, findings).
  - A **feature** task is anchored by its `design.md` (`type: feature`).
  - **Any other** task (audit, cleanup, infra, tooling, research) is anchored by a short `README.md`,
    so a paused folder does not read as live feature work.
  - Feature-vs-non-feature is the anchor doc's `type:`, NOT a different folder.
- **A standing decision** owned by no single task lives where it is ENFORCED (a `.claude/rules/*.md`,
  `CLAUDE.md`, or the `wiki/` page it governs), not in a separate decisions pile. A decision OWNED by
  a task lives in that task's folder.
- **A multi-facet program** (a long initiative across many sessions) gets ONE folder grouping its
  facets (`docs/tasks/<program>/<facet>/`), not flat siblings.
- **Closed work archives, it does not linger.** When a task ships and its durable content is folded
  into `wiki/`, `git mv` its folder to `docs/_archive/tasks/` (frozen). So `docs/tasks/` shows only
  in-flight work.

Drop the redundant `<task-slug>-` prefix from filenames inside the folder; the folder already names
the task.

## Frontmatter

Every `.md` carries YAML frontmatter:

```yaml
---
type: feature | infra | audit | research | concept
status: design | wip | shipped | paused | archived
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [<area>, ...]
---
```

## Layout

```
docs/
  README.md            this rule
  guide/               how to use THIS template (delete once onboarded)
  feedback/            field reports on workflow/tooling friction (one channel; see its README)
  tasks/
    README.md          in-flight task table
    _template/         copy this to start a task (design.md OR README.md anchor)
    <name>/            one folder per active task
  _archive/
    tasks/             closed task folders (frozen)
```

## Start a task

```bash
cp -r docs/tasks/_template docs/tasks/my-thing
```

Keep `design.md` for a feature; keep `README.md` for anything else. Delete the other.
