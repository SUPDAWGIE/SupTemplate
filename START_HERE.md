# Start Here

The first thing a human should read after cloning the template.

---

## Five-minute onboarding

### 1. Run the init script

```bash
# macOS / Linux / Git Bash (Windows)
./init.sh

# Windows-native (PowerShell)
pwsh ./init.ps1
```

It prompts for:

- `[PROJECT_NAME]` — short name (used in log output, titles)
- `[PROJECT_DESCRIPTION]` — one sentence (used in `CLAUDE.md`, `wiki/overview.md`)
- `[BUILD_COMMAND]` — e.g. `npm run build`, `cargo build`, `make`, or blank
- `[TEST_COMMAND]` — e.g. `npm test`, `pytest`, `cargo test`, or blank
- `[PRIMARY_LANGUAGE]` — e.g. `TypeScript`, `Rust`, `Python`, `Go`
- `[LOG_CATEGORY_PREFIX]` — prefix for your log identifiers, e.g. `Acme`
- `[SKILL_PREFIX]` / `[CLASS_PREFIX]` — optional; leave blank to skip

Then it substitutes placeholders across the tree, seeds `.claude/settings.local.json`, and stamps
`template-version.txt`. Idempotent — safe to re-run.

### 2. Verify the placeholder sweep

```bash
./scripts/find-placeholders.sh
```

If it prints anything, init missed a spot. Fix by hand or re-run.

### 3. Set your always-on invariants

Edit `.claude/critical-rules.txt` — the 3-8 non-negotiables printed at every session start. Replace
the examples with your project's real invariants.

### 4. Launch Claude Code

```bash
claude
```

The session-start hook should fire with a short briefing.

### 5. Try the front door

```
/sup-spec add a small example feature
```

`/sup-spec` reads context, asks a couple of questions, and routes you into the design flow. (Or run
`/sup-session-start` for just a context briefing; if a skill errors, `/sup-hook-check` debugs the hooks.)

### 6. Commit the initialized state

```bash
git add .
git commit -m "chore: initialize from SupTemplate"
```

---

## What's optional

Shipped disabled:

| Feature | Why opt-in | How to enable |
|---|---|---|
| `claude-obsidian` plugin (wiki workflow) | Requires an external plugin install | [extras/obsidian-plugin.md](extras/obsidian-plugin.md) |
| Shadow-branch commit hook | Adds a git ref | [extras/shadow-branch.md](extras/shadow-branch.md) |
| MCP servers | Per-project; no universal default | [extras/mcp-servers.md](extras/mcp-servers.md) |
| Vault search, run dashboard, Claude Code mods | Setup cost; useful once the project has long runs or many docs | [extras/README.md](extras/README.md) |

The `terse` output style is **on** by default (`outputStyle` in `.claude/settings.json`). Switch it inside
Claude with `/output-style verbose`, `review` or `ELI5`, or remove the line.

---

## Where to look next

- **[docs/guide/getting-started.md](docs/guide/getting-started.md)** — Day 1 / Week 1 / Month 1 walkthrough. Start here after init.
- **[CLAUDE.md](CLAUDE.md)** — what Claude reads every session; the dev flow and conventions.
- **[.claude/docs/development-workflow.md](.claude/docs/development-workflow.md)** — the workflow from request to checked delivery in full.
- **[.claude/agents/_index.md](.claude/agents/_index.md)** — the seven default agents and when each fires.
- **[.claude/skills/README.md](.claude/skills/README.md)** — the default + optional skills, grouped.
- **[memory/README.md](memory/README.md)** — where per-project memory lives and what to save.

Once you have onboarded, delete `docs/guide/` — your project's own working docs live in `docs/tasks/`.

---

## Troubleshooting

**Hooks don't fire.** Check `.claude/settings.json` — hook paths are relative to the repo root. On Windows, confirm Git Bash is installed (bundled with Git for Windows), not just PowerShell.

**`init.sh` fails on Windows.** Use `init.ps1`, or run `bash init.sh` from a Git Bash terminal.

**A file still has `[PLACEHOLDER]` after init.** init rewrites `CLAUDE.md`/`README.md`/`START_HERE.md`/`CHANGELOG.md` and everything under `.claude/`, `wiki/`, `memory/`, `docs/`, `extras/`. If a placeholder survives elsewhere, add that path to `scripts/find-placeholders.sh` and fix by hand.

**Claude doesn't apply a rule.** Rules auto-load by `paths:` scope — open a file the rule targets and confirm it loads. Rules do NOT need `@`-import in `CLAUDE.md`.

---

## Questions?

- Template issues: file in the SupTemplate repo.
- Claude Code questions: [Claude Code docs](https://docs.claude.com/claude-code).
- Your project's own docs: `docs/` (working) and `wiki/` (durable).

Welcome aboard.
