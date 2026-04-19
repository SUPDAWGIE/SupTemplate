# Documentation standards

Rules for writing documentation in this project. Applies to the `wiki/` knowledge base, `docs/` template guides, and any `*.md` checked into the repo.

---

## Frontmatter

Every wiki page carries YAML frontmatter:

```yaml
---
type: system | feature | concept | index | meta | entity
status: active | design | wip | shipped | archived | evergreen
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [domain, ...]
---
```

`docs/` template guides may skip frontmatter; they're human-facing prose, not wiki-indexable.

---

## Wikilinks

If you use the `claude-obsidian` plugin, intra-wiki links use `[[Page Name]]` syntax:

- Same folder: `[[page-name]]`
- Other folder: `[[folder/page-name]]`
- Display text: `[[folder/page|Display Text]]`

Prefer flat filenames; avoid unnecessary path prefixes in wikilinks.

If you're **not** using the wiki plugin, use standard Markdown links: `[Display text](./path/to/file.md)`.

---

## Folders

Suggested layout under `wiki/` (mix and match as your project needs):

| Folder | Contents |
|---|---|
| `architecture/` | Architecture Decision Records (ADRs) |
| `features/` | In-progress and shipped feature designs |
| `debug/` | Postmortems, crash analyses, bug investigations |
| `concepts/` | Reusable patterns and gotchas |
| `entities/` | People, tools, external systems |
| `questions/` | Filed Q&A |
| `meta/` | Dashboards, lint reports, changelog history |
| `notes/` | Catch-all |

Add domain folders as needed (e.g. `api/`, `ui/`, `data/`). Document each in `wiki/index.md`.

---

## Immutable rules

- **`hot.md`** (optional) is overwritten each session; treat as ephemeral cache, never append.
- **`log.md`** is append-only, newest entries at top.
- **`.raw/`** (if you use it) is an immutable source mirror. Never edit.
- **No em dashes** in wiki content. Use periods, commas, colons, or parentheses.
- **BOM preservation:** don't strip BOM from files that have one. When writing programmatically, prefer `Edit` over `Write` to preserve encoding.

---

## Feature doc lifecycle

1. Create `wiki/features/<name>/design.md` with `status: design`.
2. When implementation starts: update frontmatter to `status: wip`.
3. When the feature ships: fold content into the relevant domain page, set `status: shipped`. Optionally archive or delete the feature folder (git history preserves it).

---

## Index discipline

- Every domain has a `README.md` (or `_index.md`) orientation page.
- `wiki/index.md` is the master catalog — update when adding or removing a page.
- `wiki/features/_index.md` tracks feature status tables.

---

## Wiki plugin integration (optional)

If the `claude-obsidian` plugin is enabled (see `extras/obsidian-plugin.md`):

- `ingest [source]` — process `.raw/` file into wiki pages
- `query: [question]` — answer from wiki graph
- `lint the wiki` — orphan + dead-link + stale-claim health check
- `/save` — file the current conversation as a wiki note
- `/canvas` — add to the visual canvas layer

Without the plugin, the `wiki/` folder is plain Markdown you edit by hand.
