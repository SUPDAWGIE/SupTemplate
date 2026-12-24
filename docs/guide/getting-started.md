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

The init script prompts for `[PROJECT_NAME]`, `[PROJECT_DESCRIPTION]`, `[BUILD_COMMAND]`, `[TEST_COMMAND]`, `[PRIMARY_LANGUAGE]`, `[LOG_CATEGORY_PREFIX]`, and optionally `[SKILL_PREFIX]` / `[CLASS_PREFIX]` (leave those two blank to skip). It then:

- Substitutes placeholders across the template tree
- Seeds `.claude/settings.local.json` from the example
- Stamps `template-version.txt`
- Leaves the template ready to use

Idempotent — safe to re-run. Sanity-check:

```bash
./scripts/find-placeholders.sh   # should report the template is clean
```

If anything was missed, fix by hand or re-run init.

### 2. Set your always-on invariants

Open `.claude/critical-rules.txt` and replace the examples with your project's 3-8 non-negotiables. These load on **every** request (they're also printed by the session-start hook), so keep the list short and only for rules that must hold even when no path-scoped rule matches.

### 3. Launch Claude Code

```bash
claude
```

You'll see the session-start hook fire with a briefing: branch, recent commits, WIP tasks, your critical rules, and the session-state anchor.

### 4. Try the session briefing

```
/sup-session-start
```

This prints a short summary: branch, uncommitted files, last session's state, active work.

### 5. Meet the front door

`/sup-spec` is the entry point of the development flow. Give it a rough idea; it reads context, asks a couple of questions, and **routes** you to the right design skill (`/sup-design-feature`, `/sup-improve`, `/sup-diagnose`, or `/sup-design-review`). It writes no doc itself — it just points you at the correct phase.

```
/sup-spec add a small example feature
```

The full gated pipeline (read → interview → design → clarify → contract → task-map → implement → review → ship) lives in [`.claude/docs/development-workflow.md`](../../.claude/docs/development-workflow.md).

### 6. Track your work

The first thing you usually do is describe what you're about to work on. Claude updates `production/session-state/active.md` to track it:

> I'm going to add a new feature: users can export their data as CSV.

Claude writes the state file; subsequent sessions pick it up automatically.

### 7. Commit

```
/sup-commit
```

Claude drafts a conventional-commit message for this task's exact files, then commits after you confirm.

---

## Week 1 — the common skills

The template ships **19 default skills** (grouped in [`.claude/skills/README.md`](../../.claude/skills/README.md)). The ones you'll reach for first:

| Skill | When |
|---|---|
| `/sup-spec <idea>` | Front door — route a rough idea to the right design path |
| `/sup-design-feature <name>` | Design a brand-new feature (question-led, with a folded self-review) |
| `/sup-improve <name>` | Design a rework/extension of an EXISTING system |
| `/sup-diagnose <bug>` | Investigate a bug → reviewed fix-plan (plan-only by default) |
| `/sup-design-review <name>` | Deep multi-perspective review via parallel subagents → unified verdict |
| `/sup-code-review` | Review changed/staged code before committing |
| `/sup-test` | Run `[TEST_COMMAND]` and get a clean pass/fail summary |
| `/sup-build` | Run `[BUILD_COMMAND]`; classify and optionally fix the first error |
| `/sup-commit` | Conventional commit of this task's exact files |
| `/sup-pr` | Open a PR with a real description |
| `/sup-tech-debt` | Scan, categorize, and prioritize technical debt |

### The agents

The template ships **7 generic agents** ([`.claude/agents/_index.md`](../../.claude/agents/_index.md) is canonical). Dispatch via the `Agent` tool or implicitly through a skill:

| Agent | When |
|---|---|
| `software-architect` | High-level design — SOLID / coupling / abstractions / refactoring |
| `build-debugger` | Build failures — isolates the first error, proposes the minimal fix |
| `test-automation` | Test design, flake triage, coverage gaps |
| `llm-ai-specialist` | Maintain the Claude Code infra (agents, skills, hooks, prompts) |
| `design-clarifier` | Clean-context adversary — ambiguity or failure-mode hunt (read-only) |
| `design-critic` | Clean-context coherence critic — cross-section drift, edit damage (read-only) |
| `design-paraphraser` | Clean-context reader — restates a design so a gap with the brief shows (read-only) |

The clean-context readers aren't dispatched by hand — the design skills call them.

### The rules

Coding standards live in `.claude/rules/*.md`. Claude Code **auto-discovers** them every session and `paths:`-scopes each, so a rule loads only when you touch a file matching its `paths:` glob. **There is no `@`-import** — the loading mechanism is the `paths:` frontmatter.

Rules that ship: `docs.md`, `repo-layout.md`, `tests.md`, `commits.md`, `build.md`, `code-standards.md` (plus `_template.md` to copy). Edit any of these to match your conventions. See [writing-rules.md](writing-rules.md).

The exception is `.claude/critical-rules.txt` — the always-on invariants that apply on every change regardless of path scope.

### The session state

`production/session-state/active.md` is your persistent anchor. Update it at milestones (feature started, design reviewed, tests passing). The `pre-compact.sh` hook preserves it across compaction, and the statusline reads the STATUS block for breadcrumb display. See [memory-patterns.md](memory-patterns.md).

---

## Month 1 — extending the template

Once you're comfortable:

### Enable optional features

Check `extras/`:

- **`extras/obsidian-plugin.md`** — enable the `claude-obsidian` plugin to unlock ingest, query, lint, save, canvas
- **`extras/shadow-branch.md`** — auto-commit Claude edits to a separate git branch for per-edit review
- **`extras/mcp-servers.md`** — wire custom MCP servers for project-specific tooling

Enable with `./scripts/enable-extra.sh <name>`.

### Customize agents, skills, and rules

- **Add a rule:** copy `.claude/rules/_template.md`, set its `paths:` glob. No `@`-import needed. See [writing-rules.md](writing-rules.md).
- **Add an agent:** copy `.claude/agents/_template.md`, pick a model, write a trigger-style description, list minimal tools. See [customizing-agents.md](customizing-agents.md).
- **Add a skill:** copy `.claude/skills/_template/SKILL.md.template`. Skills carry the `sup-` prefix by default. See [customizing-skills.md](customizing-skills.md).
- **Promote an optional skill or agent:** move it from `optional/` up into `.claude/skills/` or `.claude/agents/`.

### Output styles

Switch response style for your taste:

```
/output-style terse     # dense, no preamble, diffs-over-prose
/output-style verbose   # thorough, teaches, shows trade-offs
/output-style review    # read-only — analysis without edits
/output-style default   # Claude's built-in style
```

### Track template drift

```bash
./scripts/check-template-updates.sh
```

Compares your local `template-version.txt` (currently `2.0.0-alpha`) against the upstream `CHANGELOG.md`. See [back-port-from-upstream.md](back-port-from-upstream.md) for the back-port ritual.

### Build your own wiki

`wiki/` is the durable knowledge base. It works as plain Markdown out of the box, or as a graph with the `claude-obsidian` plugin. See [wiki-workflow.md](wiki-workflow.md).

---

## Troubleshooting

**Init prints odd characters or fails.** Run it from Git Bash (Windows) or a POSIX shell (macOS/Linux). PowerShell users: `pwsh ./init.ps1`.

**Hooks don't fire.** Verify with `/sup-hook-check` (optional skill — move it from `.claude/skills/optional/` to `.claude/skills/`). Most common cause on non-Windows: script not executable — `chmod +x .claude/hooks/*.sh`.

**Session state keeps resetting.** The `session-start.sh` hook only creates the file if it's missing. If it keeps resetting, something else is deleting it — check `.gitignore` (the state file should be tracked, not ignored).

**Placeholders remain after init.** Run `./scripts/find-placeholders.sh`. Fix by hand or re-run init.

**Claude doesn't apply a rule.** Rules auto-load by `paths:` scope — open a file the rule targets and confirm it loads. Rules do **not** need `@`-import in `CLAUDE.md`.

**The wiki plugin isn't working.** Check `.claude/settings.json` enables the `claude-obsidian` plugin, then restart the Claude session. See `extras/obsidian-plugin.md`.

---

## Philosophy

Three principles underlie the template:

1. **The file is the memory, not the conversation.** See [`.claude/docs/context-management.md`](../../.claude/docs/context-management.md).
2. **Layered specificity.** `CLAUDE.md` loads every request → path-scoped rules apply to their files → agent prompts load on dispatch → skills load explicitly. Each layer narrows scope.
3. **Minimal opinions, maximum leverage.** Default surface is small; `extras/` and `optional/` extend it.

Start with the defaults. Override only when you've hit the real edge of what they support.

---

Once you have onboarded, delete `docs/guide/` — your project's own working docs live in `docs/tasks/` (see [`../README.md`](../README.md)).
