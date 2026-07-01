# SupTemplate

> **A generic, Claude-only project template for Claude Code.**
> Ships mature patterns for session state, hooks, agents, skills, path-scoped rules, a gated
> design-and-review flow, and an optional wiki. Domain-neutral: any language, any project type.

**New here?** Open [START_HERE.md](START_HERE.md) first.

---

## What this is

A starter template for any Claude Code project. It provides the scaffolding that is tedious to
recreate: hooks that survive context compaction, a session-state file that acts as persistent memory,
a question-driven design-and-review pipeline, a small set of default skills and agents, task-first
working docs, an opt-in Obsidian-flavored wiki, and a path-scoped rules system.

It is **not** a build system, a language starter, or a framework. It has minimal opinions and expects
customization.

---

## What's inside

```
root/
├── CLAUDE.md                  Entry point for Claude — reading order, dev flow, conventions
├── README.md                  This file
├── START_HERE.md              First-run checklist
├── CHANGELOG.md               Template version history
├── template-version.txt       Plain-text semver (diff against upstream to see drift)
├── init.sh / init.ps1         Interactive placeholder substitution
│
├── .claude/                   All Claude Code configuration
│   ├── settings.json          Permissions, hooks, statusline, output-style slot
│   ├── critical-rules.txt     Always-on invariants (printed at session start)
│   ├── agents/                6 default specialists + _template (+ optional/)
│   ├── skills/                17 default skills + 7 optional (grouped in the README)
│   ├── hooks/                 8 always-on + opt-in variants under optional/
│   ├── rules/                 Path-scoped rules (auto-loaded, no @-import)
│   ├── docs/                  12 reference docs — question-engine spine + dev-flow doctrine
│   └── output-styles/         terse / verbose / review
│
├── wiki/                      Optional Obsidian-flavored durable knowledge base
│   ├── index.md · overview.md · hot.md · log.md
│   └── notes/                 Catch-all until a domain earns its own folder
│
├── docs/                      Working docs, TASK-FIRST
│   ├── README.md              the task-first rule
│   ├── guide/                 how to use THIS template (delete once onboarded)
│   ├── tasks/                 one folder per task (_template to start)
│   └── _archive/tasks/        closed tasks (frozen)
│
├── production/session-state/  Active session anchor (survives compaction)
├── memory/                    Docs + example layout for user-scoped memory
├── extras/                    Opt-in feature catalog
└── scripts/                   Helper scripts (placeholder scan, memory-path, update check)
```

---

## Quick start

```bash
git clone <this-repo> my-project
cd my-project
./init.sh            # or: pwsh ./init.ps1 on Windows-native
claude               # launches Claude Code with the template wired in
```

`init` prompts for `[PROJECT_NAME]`, `[PROJECT_DESCRIPTION]`, `[BUILD_COMMAND]`, `[TEST_COMMAND]`,
`[PRIMARY_LANGUAGE]`, `[LOG_CATEGORY_PREFIX]`, and optionally `[SKILL_PREFIX]` / `[CLASS_PREFIX]`,
resolves all placeholders, seeds `settings.local.json`, and stamps the version.

Detailed walkthrough: [docs/guide/getting-started.md](docs/guide/getting-started.md).

---

## Design principles

1. **The file is the memory.** Conversations are ephemeral; files persist across compaction, `/clear`, and crashes. `production/session-state/active.md` is the primary anchor.
2. **Question before design.** `/sup-spec` interviews before it routes; the design skills clarify ambiguity with clean-context adversary agents before anything is built.
3. **Layered specificity.** `CLAUDE.md` loads every request → path-scoped rules apply to their files → agent instructions load on dispatch → skills load explicitly. Each layer narrows scope.
4. **Minimal opinions, maximum leverage.** A small default surface; the rest lives in `extras/` and `optional/`, surfaced only when needed.
5. **Cross-platform by default.** Bash hooks run on Git Bash (Windows), macOS, and Linux; PowerShell mirrors exist where Windows-native users need them.

---

## Opt-in features

Features that add value but impose setup cost live in `extras/`, each with a one-page enable guide:

- **`extras/obsidian-plugin.md`** — wiki workflow via the `claude-obsidian` plugin (ingest, query, save, canvas)
- **`extras/shadow-branch.md`** — auto-commits of Claude-authored edits to a separate branch for per-edit review
- **`extras/mcp-servers.md`** — wiring custom MCP servers via `.mcp.json`

Enable with `./scripts/enable-extra.sh <name>` or by hand.

---

## Staying up to date

```bash
./scripts/check-template-updates.sh
```

Compares your local `template-version.txt` against the upstream `CHANGELOG.md` and lists what's new.
Back-port is manual — see [docs/guide/back-port-from-upstream.md](docs/guide/back-port-from-upstream.md).
A stale template is still useful; a stale template with a version marker is debuggable.

---

## License

MIT. Use freely, attribution appreciated.

---

## Provenance

Extracted from a production project's Claude Code infrastructure, then genericized: the question
engine, gated design pipeline, session-state discipline, and clean-context review agents predate any
domain content and were built to be reusable. See [CHANGELOG.md](CHANGELOG.md) for version history.
