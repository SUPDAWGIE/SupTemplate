# Wiki workflow

The `wiki/` folder is an optional Obsidian-flavored knowledge base. Works as plain Markdown, or as a graph via the `claude-obsidian` plugin.

---

## Two modes

### Plain Markdown (default)

Works out of the box. `wikilinks` like `[[page-name]]` render as literal text but don't cascade through a graph. You navigate by clicking links in your editor.

**Good for:** simple projects, solo devs, people who want docs without tooling overhead.

### With the claude-obsidian plugin

Unlocks:

- **`ingest [source]`** — read a file and structure it into wiki pages
- **`query: [question]`** — answer using the wiki graph with citations
- **`lint the wiki`** — orphan pages, dead links, stale claims
- **`/save`** — save a conversation as a wiki note
- **`/canvas`** — visual canvas layer for architecture diagrams etc.

Enable via [`extras/obsidian-plugin.md`](../extras/obsidian-plugin.md).

**Good for:** long-running projects, knowledge accumulation, research, multi-person wikis.

---

## Structure

```
wiki/
├── README.md                ← folder entry point
├── index.md                 ← master catalog
├── hot.md                   ← session-start cache (plugin auto-refreshes)
├── log.md                   ← append-only activity log
├── overview.md              ← project one-pager
├── _template-page.md        ← scaffold for new pages
│
├── features/                ← feature designs (WIP + shipped)
│   ├── _index.md
│   ├── _template/design.md
│   └── <feature-name>/design.md
│
├── architecture/            ← ADRs + system-level docs
│   └── README.md
│
└── notes/                   ← everything else
    └── README.md
```

Add domain folders (`core/`, `api/`, `ui/`, `debug/`, `concepts/`, `entities/`) as patterns emerge.

---

## Page conventions

### Frontmatter

Every page carries:

```yaml
---
type: system | feature | concept | index | meta | entity
title: "Page Title"
status: active | design | wip | shipped | archived | evergreen
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: [domain, ...]
---
```

### Wikilinks

- Intra-vault: `[[page-name]]` (no path if page is in the same or known folder)
- Cross-folder: `[[folder/page]]`
- Display text: `[[folder/page|Display Text]]`

### No em dashes

Use periods, commas, colons, or parentheses. Em dashes are banned in wiki content (they're a Claude tic that's annoying to edit around).

---

## The feature lifecycle

```
design → wip → shipped → (folded into domain page, feature folder archived)
```

1. `/design-feature <name>` creates `wiki/features/<name>/design.md` with `status: design`
2. You start work → manually update `status: wip` in frontmatter
3. Feature ships → fold content into the relevant domain page (e.g. `wiki/core/auth.md`), set `status: shipped`
4. After 30-60 days, consider deleting the feature folder — git history preserves it

Run `/feature-triage` (optional skill) to audit `wiki/features/` periodically.

---

## The hot cache

`wiki/hot.md` is a recent-context summary auto-maintained by the claude-obsidian plugin. It's refreshed on session start and overwritten, so:

- **Never append to hot.md.** Whatever you add gets clobbered
- **Hot.md is ephemeral.** Don't treat as source of truth
- **The plugin populates it.** If you're not using the plugin, you can still maintain hot.md by hand as a last-session summary

---

## The log

`wiki/log.md` is append-only, newest entries at top. Any significant wiki event goes here:

```markdown
## 2026-04-19
- Initialized wiki from SupTemplate v1.0.0-alpha
- Added feature design for user-auth

## 2026-04-20
- Shipped user-auth, folded into wiki/core/authentication.md
```

The plugin can auto-append; without the plugin, do it by hand as a habit.

---

## Ingestion workflow (plugin required)

Drop a source file into `.raw/`:

```bash
cp ~/Downloads/architecture-notes.md .raw/notes/architecture-notes.md
```

In Claude:

```
ingest .raw/notes/architecture-notes.md
```

The plugin reads the file, extracts entities and concepts, files new/updated pages under `wiki/`, and updates `index.md` + cross-references.

---

## Query workflow (plugin required)

```
query: how does authentication work in this project?
```

The plugin reads `hot.md` → `index.md` → relevant pages, synthesizes an answer with citations, and optionally saves the answer back as a new wiki page.

---

## Linting

```
lint the wiki
```

Reports:

- Orphan pages (no inbound links)
- Dead wikilinks (point to nonexistent pages)
- Stale claims (pages not touched in X days)
- Missing frontmatter fields

Run every ~10 ingests or monthly.

---

## When NOT to use the wiki

- Project is tiny / throwaway — overhead > value
- You already have another knowledge base (Notion, Confluence, etc.) — pick one, don't split
- Team isn't on board — a solo wiki in a team project becomes stale fast

If you don't want the wiki, `rm -rf wiki/` is safe. Nothing else in the template depends on it.

---

## Related

- `.claude/rules/docs.md` — wiki writing conventions (frontmatter, wikilinks, em-dash ban)
- [extras/obsidian-plugin.md](../extras/obsidian-plugin.md) — enable the plugin
- `wiki/README.md` — in-wiki orientation page
