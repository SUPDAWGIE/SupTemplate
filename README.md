# SupTemplate

> **A generic, Claude-only project template for Claude Code.**
> Ships mature patterns for session state, hooks, agents, skills, rules, and an optional wiki. Domain-neutral: works for any language, any project type.

**New here?** Open [START_HERE.md](START_HERE.md) first.

---

## What this is

A starter template for any Claude Code project. It provides the scaffolding that's tedious to recreate: hooks that survive context compaction, a session-state file that acts as persistent memory, a small set of default skills and agents, an opt-in Obsidian-flavored wiki, and a layered rules system.

It is **not** a build system, a language starter, or a framework. It has minimal opinions and expects customization.

---

## What's inside

```
root/
├── CLAUDE.md                  Entry point for Claude — reading order + @-imported rules
├── README.md                  This file
├── START_HERE.md              First-run checklist
├── CHANGELOG.md               Template version history
├── template-version.txt       Plain-text semver (diff against upstream to see drift)
├── init.sh / init.ps1         Interactive placeholder substitution
│
├── .claude/                   All Claude Code configuration
│   ├── settings.json          Permissions, hooks, statusline, output-style slot
│   ├── agents/                3 default + 1 optional
│   ├── skills/                13 default + 7 optional
│   ├── hooks/                 4 always-on + 3 opt-in
│   ├── rules/                 Scoped rules (@-imported from CLAUDE.md)
│   ├── docs/                  context-management + hooks-reference
│   └── output-styles/         terse / verbose / review
│
├── wiki/                      Optional Obsidian-flavored knowledge base
│   ├── features/              Feature design docs
│   ├── architecture/          ADRs
│   └── notes/                 Everything else
│
├── production/session-state/  Active session anchor (survives compaction)
├── memory/                    Docs + example layout for user-scoped memory
├── extras/                    Opt-in feature catalog
├── scripts/                   Helper scripts (placeholder scan, memory-path, etc.)
└── docs/                      Template consumer documentation
```

---

## Quick start

```bash
git clone <this-repo> my-project
cd my-project
./init.sh            # or: pwsh ./init.ps1 on Windows-native
claude               # launches Claude Code with the template wired in
```

The `init` script prompts for `[PROJECT_NAME]`, `[BUILD_COMMAND]`, `[TEST_COMMAND]`, `[LOG_CATEGORY_PREFIX]`, `[PRIMARY_LANGUAGE]`, resolves all placeholders, seeds `settings.local.json`, and stamps the version.

Detailed walkthrough: [docs/getting-started.md](docs/getting-started.md) (Day 1 / Week 1 / Month 1 progressive disclosure).

---

## Design principles

1. **The file is the memory.** Conversations are ephemeral; files on disk persist across compaction, `/clear`, and crashes. `production/session-state/active.md` is the primary anchor.
2. **Layered specificity.** `CLAUDE.md` loads every request → scoped rules (via `@-import`) apply to their domains → agent instructions load on invocation → skills load explicitly. Each layer narrows scope.
3. **Minimal opinions, maximum leverage.** Three agents, thirteen default skills, four always-on hooks. The rest is optional — surface only when you need it.
4. **Progressive disclosure.** `docs/getting-started.md` has Day 1, Week 1, and Month 1 sections. First-time users never see the full surface area at once.
5. **Cross-platform by default.** Bash hooks work on Git Bash (Windows), macOS bash 3.2+, and Linux. PowerShell mirrors exist where Windows-native users need them.

---

## Opt-in features

Features that add value but impose setup cost live in `extras/`. Each has a one-page enable guide:

- **`extras/obsidian-plugin.md`** — wiki workflow via the `claude-obsidian` plugin (ingest, query, save, canvas)
- **`extras/shadow-branch.md`** — auto-commits of Claude-authored edits to a separate git branch for per-edit review
- **`extras/mcp-servers.md`** — wiring custom MCP servers via `.mcp.json`

Enable via `./scripts/enable-extra.sh <name>` or by hand.

---

## Staying up to date

Template evolves. To check for updates:

```bash
./scripts/check-template-updates.sh
```

This compares your local `template-version.txt` against the upstream `CHANGELOG.md` and lists what's new. Back-port is manual — see [docs/back-port-from-upstream.md](docs/back-port-from-upstream.md).

Realistic cadence: upstream evolves monthly; downstream projects are expected to lag by 3–6 months and cherry-pick improvements. A stale template is still useful; a stale template with a version marker is debuggable.

---

## License

MIT. Use freely, attribution appreciated.

---

## Provenance

Derived from [SupProject](https://github.com/[upstream]) (Vessel — UE5/VR adventure + Auto-Arena mode). The Claude Code infrastructure extracted here predates domain content and was designed to be reusable.

See [CHANGELOG.md](CHANGELOG.md) for version history.
