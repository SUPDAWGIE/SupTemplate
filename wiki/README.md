# Wiki

The project's DURABLE knowledge base: system docs, domain pages, cross-cutting concepts. Optional but
recommended. WORKING docs (feature designs, handoffs, reviews, plans, findings) do NOT live here, they
live in `docs/` (task-first). See [`.claude/rules/docs.md`](../.claude/rules/docs.md) for the split.

---

## How to use

Designed for the `claude-obsidian` plugin workflow (ingest, query, save, canvas), but works as plain
Markdown without it (wikilinks degrade to text; the structure still holds).

To enable the plugin: see [`extras/obsidian-plugin.md`](../extras/obsidian-plugin.md).

---

## Structure

| File / Folder | Purpose |
|---|---|
| `index.md` | Master catalog, keep current as domain pages are added |
| `hot.md` | Session hot-cache (overwritten each session) |
| `log.md` | Append-only activity log (newest at top) |
| `overview.md` | Project one-pager |
| `ideas.md` | Parking list: good ideas that are not for now |
| `known-issues.md` | Parking list: small known problems that are not worth a fix now |
| `_template-page.md` | Starter for new wiki pages |
| `notes/` | Catch-all knowledge until a domain earns its own folder |

Add domain folders as the project grows durable knowledge: `core/`, `api/`, `ui/`, `data/`, whatever
fits. Give each an `_index.md` and document it in `index.md`.

---

## Conventions

See [`.claude/rules/docs.md`](../.claude/rules/docs.md) for the full spec:

- Every page carries YAML frontmatter (`type`, `status`, `created`, `updated`, `tags`).
- Wikilinks for intra-wiki refs.
- No em dashes in wiki content, use periods, commas, colons, parentheses.
- `hot.md` is ephemeral (overwritten every session).
- `log.md` is append-only (newest first).

---

## Adding a page

1. Copy `_template-page.md` into the right domain folder.
2. Set frontmatter.
3. Write the content.
4. Link it from `index.md` and the domain's `_index.md`.

---

## Where feature designs go

Feature design docs are WORKING docs, so they live in `docs/tasks/<name>/design.md`, NOT the wiki
(`/sup-design-feature` scaffolds one). When a feature ships, fold its durable content into the relevant
wiki domain page and set the design's `status: shipped`. This keeps the wiki evergreen and the
in-flight churn in `docs/`.
