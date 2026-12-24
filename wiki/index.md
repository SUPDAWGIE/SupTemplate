---
type: index
title: "Wiki Index"
created: 2026-04-19
updated: 2026-07-01
tags: [index, meta]
status: evergreen
---

# Wiki Index, [PROJECT_NAME]

Master catalog for the project knowledge base. The wiki is the DURABLE knowledge DB (system docs,
domain pages, concepts). WORKING docs (feature designs, handoffs, reviews, plans, findings) live in
`docs/`, organized task-first (`docs/tasks/<name>/`), NOT here. See `.claude/rules/docs.md`.

Navigation: [[hot]] | [[log]] | [[overview]]

---

## Overview

[[overview]], what [PROJECT_NAME] is, one-pager.

---

## Domains

Add a domain folder as an area of the project grows durable knowledge. Each domain gets an `_index.md`
orientation page; link it here.

| Domain | Start here | Purpose |
|---|---|---|
| `notes/` | [[notes/README]] | Catch-all until a domain earns its own folder |

<!-- Examples to add as you grow (one _index.md per domain):
| `core/`     | [[core/_index]]     | Foundational systems |
| `api/`      | [[api/_index]]      | API design + endpoints |
| `ui/`       | [[ui/_index]]       | UI patterns |
| `data/`     | [[data/_index]]     | Data model + persistence |
| `concepts/` | [[concepts/_index]] | Cross-cutting patterns, gotchas |
| `debug/`    | [[debug/_index]]    | Postmortems, investigations |
-->

---

## Parking lists

- [[ideas]]: good ideas that are not for now.
- [[known-issues]]: small known problems that are not worth a fix right now.

---

## Recent

See [[log]] for the append-only activity log.

---

## Discipline

- Add a wiki page, link it here and in its domain `_index.md`.
- Remove a page, remove the link here.
- A feature ships: fold its durable content from `docs/tasks/<name>/design.md` into the relevant
  domain page, then archive the task folder.
- Run `lint the wiki` (claude-obsidian plugin) periodically to catch orphans and dead links.
