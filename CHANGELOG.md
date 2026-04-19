# Changelog

All notable changes to this template are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0-alpha] — 2026-04-19

Initial template, extracted and genericized from SupProject (Vessel, a UE5/VR/Auto-Arena project) after the 2026-04-18 Claude Integration Refresh. All UE5/VR/game references removed; patterns retained.

### Added

- **Claude Code infrastructure** (`.claude/`):
  - `settings.json` with permissions tiers (`allow`/`ask`/`deny`), hooks wiring, statusline, `outputStyle` slot, `env` slot
  - `settings.local.json.example` — per-developer overrides
  - `.mcp.json.example` — scaffold for MCP servers
  - `statusline.sh` (+ `statusline.ps1` fallback) — reads `production/session-state/active.md` STATUS block
- **Hooks** (`.claude/hooks/`):
  - Always-on: `session-start.sh`, `pre-compact.sh`, `session-stop.sh`, `log-agent.sh`
  - Opt-in (`hooks/optional/`): `validate-commit.sh`, `validate-push.sh`, `claude-shadow-commit.sh`
- **Agents** (`.claude/agents/`):
  - `software-architect.md`, `build-debugger.md`, `test-automation.md`
  - Optional: `agents/optional/llm-ai-specialist.md`
  - `_template.md` + `README.md`
- **Skills** (`.claude/skills/`):
  - Default (13): `session-start`, `design-feature`, `design-review`, `code-review`, `commit`, `pr`, `review-pr`, `release-notes`, `incident`, `architecture-decision`, `tech-debt`, `test`, `build`
  - Optional (7): `shadow-log`, `shadow-reset`, `hook-check`, `test-coverage-delta`, `feature-triage`, `scope-check`, `reverse-document`
  - `_template/` + `README.md`
- **Rules** (`.claude/rules/`):
  - `_template.md`, `docs.md`, `tests.md`, `commits.md`, `build.md`
- **Docs** (`.claude/docs/`):
  - `context-management.md` (file-is-memory philosophy, language-neutral)
  - `hooks-reference.md`
- **Output styles** (`.claude/output-styles/`):
  - `terse.md`, `verbose.md`, `review.md`
- **Wiki skeleton** (`wiki/`):
  - `index.md`, `log.md`, `overview.md`, `_template-page.md`, `README.md`
  - `features/_template/design.md`
  - `architecture/README.md`, `notes/README.md`
- **Session state** (`production/session-state/active.md`) — pre-seeded empty template
- **Memory docs** (`memory/`):
  - `README.md` — points to user-scoped Claude memory dir, explains path resolution per-OS
  - `MEMORY.md` — editable index with commented examples
- **Source archive** (`.raw/README.md`) — optional plugin-dependent ingest folder
- **Extras catalog** (`extras/`) — opt-in feature guides:
  - `README.md`, `obsidian-plugin.md`, `shadow-branch.md`, `mcp-servers.md`
- **User docs** (`docs/`) — template consumer guides:
  - `getting-started.md` (Day 1 / Week 1 / Month 1 progressive disclosure)
  - `customizing-agents.md`, `customizing-skills.md`, `writing-rules.md`, `memory-patterns.md`, `back-port-from-upstream.md`
- **Bootstrap scripts** (`scripts/`):
  - `find-placeholders.sh` — scan for unresolved `[PLACEHOLDER]` markers
  - `memory-path.sh` — resolve user-scoped Claude memory dir
  - `enable-extra.sh` — apply opt-in feature snippets
  - `check-template-updates.sh` — diff against upstream CHANGELOG
- **Init scripts** (root): `init.sh` + `init.ps1` — interactive placeholder substitution
- **Version marker**: `template-version.txt` (plain-text semver)

### Placeholders

Users substitute the following at init time:
- `[PROJECT_NAME]`
- `[PROJECT_DESCRIPTION]`
- `[BUILD_COMMAND]`
- `[TEST_COMMAND]`
- `[LOG_CATEGORY_PREFIX]`
- `[PRIMARY_LANGUAGE]`

### Decisions

Locked decisions are documented in `PLAN.md` (to be generated once the SupTemplate location is bootstrapped).

### Known limitations

- Hooks assume Bash (`#!/usr/bin/env bash`). Windows users run via Git Bash. A PowerShell mirror is provided for `statusline` and `init` only.
- `claude-obsidian` plugin workflow is opt-in; wiki structure ships regardless.
- Shadow-branch commit workflow is opt-in; skills `shadow-log` and `shadow-reset` live in `skills/optional/`.
