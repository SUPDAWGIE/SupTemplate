---
type: index
title: "Notes"
created: 2026-04-19
updated: 2026-04-19
tags: [index, notes]
status: evergreen
---

# Notes

Catch-all knowledge base. Pattern docs, gotchas, investigation notes, pointers.

Navigation: [[../index|wiki index]] | [[../hot|hot]]

---

## When to put a page here

- It's not a feature (those go in `../features/`)
- It's not an architectural decision (those go in `../architecture/`)
- It's reference material, a pattern writeup, a gotcha, or an investigation log

As patterns emerge, graduate pages to dedicated domain folders (`core/`, `api/`, `ui/`, `debug/`, `concepts/`, etc.) — `notes/` is the nursery.

---

## Pages

| Page | Description |
|---|---|
| <!-- [[example-gotcha]] | One-line description --> |

---

## Graduation

When a page becomes part of a coherent domain (3+ related pages), create a domain folder:

```
wiki/
├── notes/
│   ├── README.md
│   └── (some pages move out)
└── <domain>/
    ├── README.md              ← domain index
    ├── <page-1>.md            ← graduated from notes
    ├── <page-2>.md            ← graduated from notes
    └── ...
```

Add the new domain to `wiki/index.md`.
