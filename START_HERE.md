# Start Here

Welcome. This file is the first thing a human should read after cloning the template.

---

## Five-minute onboarding

### 1. Run the init script

```bash
# macOS / Linux / Git Bash (Windows)
./init.sh

# Windows-native (PowerShell)
pwsh ./init.ps1
```

The script prompts for:

- `[PROJECT_NAME]` — the short name for your project (used in log output, window titles)
- `[PROJECT_DESCRIPTION]` — one-sentence description (used in `CLAUDE.md` and `wiki/overview.md`)
- `[BUILD_COMMAND]` — e.g. `npm run build`, `cargo build`, `make`, or leave empty
- `[TEST_COMMAND]` — e.g. `npm test`, `pytest`, `cargo test`, or leave empty
- `[LOG_CATEGORY_PREFIX]` — prefix for your project's log identifiers, e.g. `MyApp` or `Acme`
- `[PRIMARY_LANGUAGE]` — e.g. `TypeScript`, `Rust`, `Python`, `Go`

It then:

1. Substitutes placeholders in all template files
2. Copies `.claude/settings.local.json.example` → `.claude/settings.local.json`
3. Stamps `template-version.txt` so you can diff against upstream later
4. Writes your initial `memory/MEMORY.md` preface

If any step feels wrong, you can re-run it: the script is idempotent.

### 2. Verify the placeholder sweep

```bash
./scripts/find-placeholders.sh
```

If this prints anything, the init missed a spot. Fix by hand or re-run init.

### 3. Launch Claude Code

```bash
claude
```

You should see the session-start hook fire with a short briefing.

### 4. Try one skill

```
/session-start
```

This should print a context briefing. If it errors, run `/hook-check` (optional skill) to debug.

### 5. Commit the initialized state

```bash
git add .
git commit -m "chore: initialize from SupTemplate v1.0.0"
```

---

## What's optional

These features are shipped disabled:

| Feature | Why opt-in | How to enable |
|---|---|---|
| `claude-obsidian` plugin (wiki workflow) | Requires an external plugin install | [extras/obsidian-plugin.md](extras/obsidian-plugin.md) |
| Shadow-branch commit hook | Changes your git config surface (adds a ref) | [extras/shadow-branch.md](extras/shadow-branch.md) |
| MCP servers | Per-project; no universal default | [extras/mcp-servers.md](extras/mcp-servers.md) |
| Output-style `terse` / `verbose` / `review` | Personal preference | `/output-style terse` (inside Claude) |

---

## Where to look next

- **[docs/getting-started.md](docs/getting-started.md)** — Day 1 / Week 1 / Month 1 walkthroughs. Start here after the init.
- **[CLAUDE.md](CLAUDE.md)** — what Claude reads every session. Customize to your project's conventions.
- **[.claude/agents/README.md](.claude/agents/README.md)** — the three default agents and when each fires.
- **[.claude/skills/README.md](.claude/skills/README.md)** — the thirteen default skills, grouped by use case.
- **[docs/memory-patterns.md](docs/memory-patterns.md)** — how the memory system works, where your real memory lives, what to save vs. what not to.

---

## Troubleshooting

**Hooks don't fire.** Check `.claude/settings.json` — hook paths must be relative to the repo root. If on Windows, confirm you have Git Bash (bundled with Git for Windows) and not just PowerShell.

**`init.sh` fails on Windows.** Use `init.ps1` instead, or run `bash init.sh` from a Git Bash terminal.

**Placeholder script finds nothing, but a file still has `[PROJECT_NAME]`.** That file is probably in `docs/` — the init script only rewrites `.claude/`, `wiki/`, `memory/`, and root `.md` files by default. Add the path to `scripts/find-placeholders.sh` if you want it covered.

**Claude doesn't see your project's rules.** Check that `CLAUDE.md` has `@.claude/rules/<your-rule>.md` lines for each rule you want auto-loaded.

---

## Questions?

- Template issues: file in the SupTemplate repo
- Claude Code questions: [Claude Code docs](https://docs.claude.com/claude-code)
- Your project's own docs: `wiki/` (if you're using the Obsidian workflow) or `docs/`

Welcome aboard.
