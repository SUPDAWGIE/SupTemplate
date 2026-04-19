# .raw/ — Immutable source archive

Optional folder for source documents you want to keep pristine while referencing / ingesting them into the wiki.

---

## When to use

- You're using the `claude-obsidian` plugin and want to `ingest` from local files
- You have PDFs, transcripts, exported pages, or screenshots you want Claude to reference
- You want a canonical copy of an external document that survives the wiki's editing

Use `ingest path/to/doc.md` (plugin required) to process a file here into structured wiki pages. The original stays untouched.

---

## Rules

- **Never edit files in `.raw/`.** Treat as read-only. If the source changes, re-download to a new filename.
- **Don't commit huge binaries.** Git isn't a file store. Large PDFs / media → Git LFS or a separate asset server.
- **Do commit small source docs.** Transcripts, exported notes, small PDFs are fine.
- **Organize by source, not topic.** `.raw/` is mirror; organization lives in `wiki/`.

---

## Suggested layout

```
.raw/
├── README.md                (this file)
├── transcripts/
│   └── 2026-04-19-design-discussion.md
├── exports/
│   └── old-wiki-export.md
├── papers/
│   └── smith-2024-architecture.pdf
└── screenshots/
    └── 2026-04-19-error-flow.png
```

---

## Not using the plugin?

`.raw/` still works as plain-Markdown reference material. Claude can `Read` files here on demand; it just won't auto-index them. You can delete this folder entirely if you don't need it.
