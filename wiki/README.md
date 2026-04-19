# Wiki

The project's knowledge base. Optional but recommended.

---

## How to use

This folder is designed for the `claude-obsidian` plugin workflow (ingest, query, save, canvas). You can also use it as plain Markdown without the plugin — wikilinks degrade to text, but the structure still works.

**To enable the Obsidian plugin:** see [`extras/obsidian-plugin.md`](../extras/obsidian-plugin.md).

---

## Structure

| File / Folder | Purpose |
|---|---|
| `index.md` | Master catalog — keep this up to date as domain pages are added |
| `hot.md` | Session hot-cache (overwritten each session if you use claude-obsidian) |
| `log.md` | Append-only activity log (newest at top) |
| `overview.md` | Project description, one-pager |
| `_template-page.md` | Starter for new wiki pages |
| `features/` | Feature design docs (WIP and shipped) |
| `architecture/` | Architecture Decision Records (ADRs) |
| `notes/` | Catch-all knowledge that doesn't fit elsewhere |

Add domain folders as your project grows: `core/`, `api/`, `ui/`, `data/`, whatever fits. Document each in `index.md`.

---

## Conventions

See [`.claude/rules/docs.md`](../.claude/rules/docs.md) for the full spec:

- Every page has YAML frontmatter
- Wikilinks for intra-wiki refs (if using the plugin)
- No em dashes in wiki content — use periods, commas, colons, parentheses
- `hot.md` is ephemeral (overwritten every session)
- `log.md` is append-only (newest first)
- Feature doc lifecycle: `design` → `wip` → `shipped` (fold into domain page when shipped)

---

## Adding a page

1. Copy `_template-page.md` to the right folder
2. Set frontmatter (`type`, `status`, `created`, `updated`, `tags`)
3. Write the content
4. Link from `index.md` and the domain's `README.md`
5. (Optional) Run `lint the wiki` (via claude-obsidian plugin) to catch orphans

---

## Feature workflow

1. `/design-feature <name>` scaffolds `features/<name>/design.md` with `status: design`
2. When implementation starts, set `status: wip`
3. When shipped, fold the content into the relevant domain page and set `status: shipped`
4. Optionally archive the feature folder (git history preserves it)

---

## Not using the plugin?

Everything here works as plain Markdown. `[[wikilinks]]` render as plain text, but the folder structure, frontmatter, and discipline still pay off.
