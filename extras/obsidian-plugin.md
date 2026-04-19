# Extra: claude-obsidian plugin (wiki workflow)

Enables the wiki workflow — structured knowledge-base ingest, query, save-to-note, and canvas.

---

## What it does

- **`ingest [source]`** — read a file (or URL) and file it into the wiki as structured pages with frontmatter and wikilinks
- **`query: [question]`** — answer a question using the wiki graph (with citations)
- **`lint the wiki`** — health check: orphan pages, dead wikilinks, stale claims
- **`/save`** — save the current conversation as a wiki note
- **`/canvas`** — add content to an Obsidian canvas file

Without this plugin, `wiki/` still works as plain Markdown — wikilinks just don't cascade through a graph.

---

## Prerequisites

- Claude Code installed
- A marketplace entry pointing at the plugin (or local install)

Plugin docs: https://github.com/shofpita/claude-obsidian (adjust for your install source)

---

## Enable

### 1. Add to `.claude/settings.json`

```json
{
  "enabledPlugins": {
    "claude-obsidian@claude-obsidian-marketplace": true
  }
}
```

Merge this key into your existing `settings.json`. If you already have `enabledPlugins`, add the entry alongside existing plugins.

### 2. Verify the wiki structure

The plugin expects:

```
wiki/
├── index.md
├── hot.md
├── log.md
├── overview.md
└── <domain folders with _index.md or README.md>
```

All of these ship in the template.

### 3. Restart the Claude session

The plugin loads on session start.

### 4. Test

```
ingest path/to/some/document.md
```

Should create or update pages under `wiki/` with frontmatter and cross-links.

---

## Verify it's working

- Run `query: what do you know about X?` — you should get an answer that cites wiki pages
- Run `lint the wiki` — should scan and report orphans / dead links (clean on a fresh template)
- Check that `wiki/hot.md` gets refreshed on session start (the plugin maintains this)

---

## Configuration

The plugin has a few config knobs — consult its own docs. The template ships with sensible defaults.

---

## Disable

Remove the entry from `enabledPlugins` in `settings.json`. Restart the session. The wiki folder is left intact; you can keep using it as plain Markdown.

---

## Related files

- `.claude/rules/docs.md` — wiki conventions (frontmatter, wikilinks, folder structure)
- `wiki/README.md` — what the wiki is and how to use it
- `.raw/` — optional source archive for ingest (`.raw/README.md` explains the convention)
