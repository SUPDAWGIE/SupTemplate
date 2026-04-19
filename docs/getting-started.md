# Getting Started

Progressive-disclosure walkthrough. Read Day 1 before your first session. Come back for Week 1 when the basics feel comfortable. Month 1 is for when you want to extend the template.

---

## Day 1 — the basics (≤15 min)

### 1. Clone and init

```bash
git clone <your-fork-or-this-template> my-project
cd my-project

# macOS / Linux / Git Bash (Windows)
./init.sh

# Windows-native PowerShell
pwsh ./init.ps1
```

The init script prompts for `[PROJECT_NAME]`, `[PROJECT_DESCRIPTION]`, `[BUILD_COMMAND]`, `[TEST_COMMAND]`, `[PRIMARY_LANGUAGE]`, `[LOG_CATEGORY_PREFIX]`. It then:

- Substitutes placeholders across all template files
- Copies `.claude/settings.local.json.example` to `.claude/settings.local.json`
- Stamps `template-version.txt`
- Leaves the template ready to use

Sanity-check:

```bash
./scripts/find-placeholders.sh   # should report "Template is clean"
```

If anything was missed, fix by hand or re-run init.

### 2. Launch Claude Code

```bash
claude
```

You'll see the session-start hook fire with a banner:

```
=== [PROJECT_NAME] Session Start ===
Branch: main
Recent commits: …
Code health: 0 TODOs, 0 FIXMEs
BUILD: <your build cmd>  |  TESTS: <your test cmd>
```

### 3. Try the session briefing

```
/session-start
```

This prints a ≤15-line summary of your session: branch, uncommitted files, last session's state, active features.

### 4. Start working

The first thing you usually do is describe what you're about to work on. Claude can update `production/session-state/active.md` to track it:

> I'm going to add a new feature: user can export their data as CSV.

Claude will update the state file. Subsequent sessions pick it up automatically.

### 5. Commit

```
/commit
```

Claude drafts a conventional-commit message from your staged changes, then commits after you confirm.

---

## Week 1 — the common skills

By the end of the first week, you'll likely use:

| Skill | When |
|---|---|
| `/design-feature <name>` | Start a new feature with built-in self-review |
| `/design-review <name>` | Before implementing — dispatch parallel reviewers for multi-angle critique |
| `/code-review` | Before committing a non-trivial change |
| `/test` | Run the suite and get a clean summary |
| `/build` | Same for the build |
| `/commit` | Conventional commit from staged changes |
| `/pr` | Open a PR with a real description |
| `/tech-debt` | Scan for TODO / FIXME / HACK markers across the codebase |

### The agents

Three default agents, dispatched via the `Agent` tool or implicitly by some skills:

| Agent | When |
|---|---|
| `software-architect` | High-level design, SOLID / coupling / abstractions |
| `build-debugger` | Build failures — classifies and proposes minimal fixes |
| `test-automation` | Test design, flake triage, coverage gaps |

### The rules

Auto-loaded by Claude on every session via `@`-imports in `CLAUDE.md`:

- `.claude/rules/docs.md` — wiki conventions
- `.claude/rules/tests.md` — test discipline
- `.claude/rules/commits.md` — commit style
- `.claude/rules/build.md` — build + test commands (you filled this during init)

Edit any of these to match your project's conventions. Claude will respect them on subsequent sessions.

### The session state

`production/session-state/active.md` is your persistent anchor. Update it at milestones (feature started, design reviewed, tests passing). The `pre-compact.sh` hook preserves it across compaction, and the statusline reads the STATUS block for breadcrumb display.

---

## Month 1 — extending the template

Once you're comfortable:

### Enable optional features

Check `extras/`:

- **`extras/obsidian-plugin.md`** — enable the `claude-obsidian` plugin to unlock ingest, query, lint, save, canvas
- **`extras/shadow-branch.md`** — auto-commit Claude edits to a separate git branch for per-edit review
- **`extras/mcp-servers.md`** — wire custom MCP servers for project-specific tooling

### Customize agents and skills

- **Add a rule:** copy `.claude/rules/_template.md` and `@`-import from `CLAUDE.md`. See [writing-rules.md](writing-rules.md).
- **Add an agent:** copy `.claude/agents/_template.md`. See [customizing-agents.md](customizing-agents.md).
- **Add a skill:** copy `.claude/skills/_template/SKILL.md`. See [customizing-skills.md](customizing-skills.md).
- **Promote an optional skill:** move from `.claude/skills/optional/` to `.claude/skills/`.

### Output styles

Switch response style for your taste:

```
/output-style terse     # dense, no preamble, diffs-over-prose
/output-style verbose   # thorough, teaches, shows trade-offs
/output-style review    # read-only — analysis without edits
/output-style default   # Claude's built-in style
```

### Track template drift

Check what's new upstream:

```bash
./scripts/check-template-updates.sh
```

(Requires `UPSTREAM_URL` env var pointing at the template's raw `CHANGELOG.md`.)

See [back-port-from-upstream.md](back-port-from-upstream.md) for the cherry-pick workflow.

### Build your own wiki

If you enabled the `claude-obsidian` plugin, `wiki/` becomes a living knowledge graph. See [wiki-workflow.md](wiki-workflow.md).

---

## Troubleshooting

**Init prints odd characters or fails.** Run it from Git Bash (Windows) or a POSIX shell (macOS/Linux). PowerShell users: `pwsh ./init.ps1`.

**Hooks don't fire.** Verify with `/hook-check` (optional skill — move from `skills/optional/` to `skills/`). Most common cause: script is not executable. Fix with `chmod +x .claude/hooks/*.sh`.

**Session state keeps resetting.** The `session-start.sh` hook only creates the file if it's missing. If it keeps resetting, something else is deleting it — check your `.gitignore` (state file is not ignored; should be in git).

**Placeholders remain after init.** Run `./scripts/find-placeholders.sh`. Fix by hand or re-run init.

**Claude doesn't see project rules.** Verify `CLAUDE.md` has `@.claude/rules/<rule>.md` for each rule file. The `@`-import is the loading mechanism.

**The wiki plugin isn't working.** Check `.claude/settings.json` has `enabledPlugins.claude-obsidian@claude-obsidian-marketplace: true` and restart the Claude session.

---

## Philosophy

Three principles underlie the template:

1. **The file is the memory, not the conversation.** See `.claude/docs/context-management.md`.
2. **Layered specificity.** Global CLAUDE.md → scoped rules → agent prompts → skills. Each layer narrows scope.
3. **Minimal opinions, maximum leverage.** Default surface is small; extras extend.

Start with the defaults. Override only when you've hit the real edge of what they support.
