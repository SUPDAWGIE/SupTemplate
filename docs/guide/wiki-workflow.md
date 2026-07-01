# Wiki workflow

`wiki/` is the **durable knowledge base**: evergreen system docs, domain pages, and concepts — what an outside reader needs to understand how the project works. It works as plain Markdown out of the box, or as a graph via the `claude-obsidian` plugin.

Working docs (feature designs, handoffs, reviews, plans, findings) do **not** live here — they live in `docs/tasks/`. See [`.claude/rules/docs.md`](../../.claude/rules/docs.md) for the wiki-vs-docs split.

---

## Two modes

### Plain Markdown (default)

Works out of the box. `[[wikilinks]]` render as literal text but don't cascade through a graph; you navigate by clicking links in your editor. Good for simple projects, solo devs, and anyone who wants docs without tooling overhead.

### With the claude-obsidian plugin

Unlocks:

- **`ingest [source]`** — read a file and structure it into wiki pages
- **`query: [question]`** — answer using the wiki graph with citations
- **`lint the wiki`** — orphan pages, dead links, stale claims
- **`/save`** — save a conversation as a wiki note
- **`/canvas`** — visual canvas layer for architecture diagrams etc.

Enable via [`extras/obsidian-plugin.md`](../../extras/obsidian-plugin.md). Good for long-running projects, knowledge accumulation, research, and multi-person wikis.

---

## Structure

The template ships a deliberately minimal wiki:

```
wiki/
├── README.md               ← folder entry point
├── index.md                ← master catalog
├── overview.md             ← project one-pager
├── hot.md                  ← session-start cache (plugin auto-refreshes)
├── log.md                  ← append-only activity log
├── _template-page.md       ← scaffold for new pages
└── notes/                  ← catch-all until a domain earns its own folder
```

There is **no `features/` and no `architecture/` folder** — feature designs live in `docs/tasks/` (and fold into a domain page on ship), and ADRs are written with `/sup-architecture-decision` into the task folder or the page they govern.

Grow domain folders (`core/`, `api/`, `ui/`, `debug/`, `concepts/`, …) out of `notes/` as patterns emerge; give each an `_index.md` orientation page and register it in `index.md`.

---

## Page conventions

### Frontmatter

Every page carries:

```yaml
---
type: system | concept | index | meta
status: active | evergreen | archived
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [domain, ...]
---
```

(`feature`/`design`/`wip` statuses belong on `docs/tasks/` working docs, not on durable wiki pages.)

### Wikilinks

- Intra-vault: `[[page-name]]` (no path if the page is in the same or a known folder)
- Cross-folder: `[[folder/page]]`
- Display text: `[[folder/page|Display Text]]`

Without the plugin, use standard Markdown links: `[Display text](./path/to/file.md)`.

### No em dashes

Use periods, commas, colons, or parentheses. Em dashes are banned in wiki content.

---

## Where feature knowledge lives

The template keeps WIP scaffolding and durable knowledge apart:

```
design → wip → shipped → (durable content folds into a wiki domain page)
```

1. `/sup-design-feature <name>` creates `docs/tasks/<name>/design.md` with `status: design`.
2. Work starts → update the design's frontmatter to `status: wip`. All the feature's working docs (handoffs, reviews, plans, findings) live alongside it in the same `docs/tasks/<name>/` folder.
3. Feature ships → **fold the durable content into the relevant `wiki/<domain>/` page**, set the design's `status: shipped`, and `git mv` the task folder to `docs/_archive/tasks/` (git history preserves it).

So a shipped feature's evergreen knowledge ends up in `wiki/`; its WIP paperwork ends up archived under `docs/`.

---

## The hot cache

`wiki/hot.md` is a recent-context summary auto-maintained by the claude-obsidian plugin. It's refreshed on session start and overwritten, so:

- **Never append to `hot.md`.** Whatever you add gets clobbered.
- **It's ephemeral.** Don't treat it as source of truth.
- Without the plugin, you can still maintain it by hand as a last-session summary.

---

## The log

`wiki/log.md` is append-only, newest entries at top. Significant wiki events go here:

```markdown
## 2026-07-02
- Shipped user-auth, folded into wiki/core/authentication.md

## 2026-07-01
- Initialized wiki from SupTemplate 2.0.0-alpha
```

The plugin can auto-append; without it, do it by hand as a habit.

---

## Plugin workflows (plugin required)

Drop a source file into `.raw/` (if you use one) and ingest it:

```
ingest .raw/notes/architecture-notes.md
```

The plugin extracts entities and concepts, files pages under `wiki/`, and updates `index.md` + cross-references.

```
query: how does authentication work in this project?
```

The plugin reads `hot.md` → `index.md` → relevant pages and synthesizes a cited answer.

```
lint the wiki
```

Reports orphan pages, dead wikilinks, stale claims, and missing frontmatter. Run every ~10 ingests or monthly.

---

## When NOT to use the wiki

- Project is tiny / throwaway — overhead > value.
- You already have another knowledge base (Notion, Confluence, etc.) — pick one, don't split.
- The team isn't on board — a solo wiki in a team project goes stale fast.

If you don't want the wiki, `rm -rf wiki/` is safe. Nothing else in the template depends on it.

---

## Related

- [`.claude/rules/docs.md`](../../.claude/rules/docs.md) — wiki writing conventions + the wiki-vs-docs split
- [`../README.md`](../README.md) — the task-first working-docs rule
- [`extras/obsidian-plugin.md`](../../extras/obsidian-plugin.md) — enable the plugin
- `wiki/README.md` — in-wiki orientation page
