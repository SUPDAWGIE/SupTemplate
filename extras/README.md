# Extras — opt-in features

Features that add value but impose setup cost. Each has a one-page enable guide.

---

## Available extras

| Extra | What it does | Setup cost |
|---|---|---|
| [obsidian-plugin.md](obsidian-plugin.md) | Wiki workflow via the `claude-obsidian` plugin — ingest, query, save, canvas | Install plugin + enable in `settings.json` |
| [shadow-branch.md](shadow-branch.md) | Auto-commit Claude-authored edits to a `claude-shadow` git branch for per-edit review | Wire `claude-shadow-commit.sh` hook + a git UI to browse the branch |
| [mcp-servers.md](mcp-servers.md) | Register project-specific MCP servers for custom tool access | Copy `.claude/.mcp.json.example` → `.claude/.mcp.json` + configure |
| [ask-vault.md](ask-vault.md) | Local semantic RAG search over `wiki/` + `docs/` — cited, page-anchored answers via a `/sup-ask` skill | Copy `ask-vault/` → `Tools/`, pip install (~2 GB model, GPU strongly recommended), author a gold set + calibrate |
| [claude-mods.md](claude-mods.md) | Claude Code mods: handoff to a fresh context at a threshold, run-progress strip, answer checklist, backlog panel, context gauge | Copy `claude-mods/` → `tools/claude-mods/`, register the marketplace once per PC, enable in `settings.json` |
| [run-dashboard.md](run-dashboard.md) | Live per-run dashboard for `/sup-autopilot` and design-skill runs: stages, what was done and checked, waiting time, debt; one state file per run ID | Copy `run-dashboard/` → `tools/run_dashboard/` (Python 3.10+ stdlib only), gitignore `production/`, serve over http |

---

## Enabling an extra

Each `.md` in this folder is a self-contained guide. Open it, follow the enable steps by hand. Or:

```bash
./scripts/enable-extra.sh <name>
```

…which prints the guide for you (the script deliberately does NOT auto-edit `settings.json` — that file is sensitive and user configurations vary).

---

## Why opt-in?

Every extra in this folder has **real setup cost** (plugin install, git config change, server to run). Making them default would:

- Force every user of the template to understand every extra before they can start work
- Break the "clone and go" experience
- Couple the template to external services that may not be available

Keeping them opt-in means: **the core template stands alone; the extras extend.**

---

## Adding a new extra

1. Create `extras/<name>.md` — the guide file is what makes the extra discoverable
   (`enable-extra.sh` lists `extras/*.md`). An extra that also ships code puts it in a sibling
   `extras/<name>/` directory that the guide tells the user to copy into place.
2. Structure:
   - What it does (1-2 paragraphs)
   - Why you might want it
   - Prerequisites
   - Enable steps (copy-paste snippets for `settings.json`, scripts, commands)
   - How to verify it's working
   - How to disable / remove
3. Add a row to this README's table
4. (Optional) Update `scripts/enable-extra.sh` logic if the extra needs special handling
