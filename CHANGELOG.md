# Changelog

All notable changes to this template are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [2.0.0-alpha] — 2026-07-01

Major modernization: adopt the question-driven design pipeline and task-first working docs from
upstream. Breaking in shape (the `docs/` and `wiki/` layouts changed, rules auto-load by path instead
of `@`-import), hence the major bump. The init system, versioning, extras, and session-state
machinery are unchanged.

### Added

- **Question-engine spine** in `.claude/docs/` (10 new docs): `ask-style`, `socratic-loop`,
  `interview-depth`, `ambiguity-checks`, `development-workflow` (the gated pipeline), `iteration-loops`,
  `skill-authoring`, `subagent-orchestration`, `live-tool-orchestration`, `template-backport`.
- **Pipeline skills:** `/sup-spec` (interview-and-route front door), `/sup-improve`, `/sup-diagnose`, `/sup-handoff`.
- **Clean-context review agents:** `design-clarifier`, `design-critic`. `llm-ai-specialist` promoted
  from optional to default (now 6 default agents), with an `_index.md` roster.
- **Rules:** `repo-layout.md` (Scripts/Tools/docs/wiki/production boundaries) and `code-standards.md`
  (language-agnostic naming / logging / no-magic-values / test-location, tuned per `[PRIMARY_LANGUAGE]`).
- **Hooks:** `log-skill.sh` (skill telemetry), `validate-bash.sh` (force-push + BOM safety),
  `validate-skill-prefix.sh` (NO-OP when `[SKILL_PREFIX]` is empty), `claude-checkpoint.sh` promoted
  to default.
- **`.claude/critical-rules.txt`** — always-on invariants, printed at session start.
- **Task-first `docs/`:** `docs/README.md` (the rule), `docs/tasks/_template/` (feature `design.md`
  and non-feature `README.md` anchors), `docs/tasks/README.md`, `docs/_archive/tasks/`.
- **Placeholders** `[SKILL_PREFIX]` and `[CLASS_PREFIX]` wired into `init.sh` and `init.ps1`.

### Changed

- **`CLAUDE.md`** — rules now auto-load by `paths:` scope (the `@`-import block is gone); reading
  order leads with `critical-rules.txt` + context-management; documents the `/sup-spec` front door.
- **Memory convention** refreshed to one-home-per-fact with typed frontmatter
  (`user` | `feedback` | `project` | `reference`), pointers-not-copies, quarterly consolidation.
- **Template-usage guides** moved to `docs/guide/` so `docs/` root is task-first working docs.
- **`README.md` / `START_HERE.md`** updated for the new surface, the paths-scoped rule model, and the
  moved guide paths.

### Removed

- `wiki/architecture/` and `wiki/features/` — dissolved. ADRs now live inline in the doc/rule they
  govern; feature designs live in `docs/tasks/<name>/design.md` and fold into a wiki domain page on ship.

---

## [1.2.0-alpha] — 2026-05-02

Visibility for CLI-launched Claude sessions in third-party review tools.

### Added

- **`claude-checkpoint.sh`** (opt-in, `PreToolUse(Edit|MultiEdit|Write)`) — writes file-history snapshots in the format used by Claude Desktop / Claude Code IDE plugins. Backs up the BEFORE-state of every edited file to `~/.claude/file-history/<session_id>/<sha256-first-16>@v<n>` and appends a `file-history-snapshot` JSONL entry to the active session transcript. Without this, file-history is empty for standalone-CLI sessions because only the IDE entrypoint writes checkpoints (verified empirically: Claude Code CLI sessions have JSONL transcripts but no file-history dirs; only sessions with `entrypoint:"claude-desktop"` populate file-history).

  This makes external review tools work for CLI sessions without porting them. Confirmed format-compatibility target: panfotis/claude-changes VS Code extension. Future Rider / IntelliJ ports of the same pattern would also work for free.

### Schema reverse-engineered (2026-04-30 sample)

```json
{"type":"file-history-snapshot","messageId":"<uuid>","snapshot":{
  "messageId":"<uuid>",
  "trackedFileBackups":{"<abs_path>":{
    "backupFileName":"<sha256-first-16>@v<n>","version":<n>,"backupTime":"<iso>"
  }},
  "timestamp":"<iso>"
},"isSnapshotUpdate":<bool>}
```

### Edge cases handled in the hook

- `jq` absent → grep/sed fallback for both `tool_input.file_path` and `session_id`
- `session_id` missing from stdin → fall back to most-recent JSONL in the project's `~/.claude/projects/<dir-name>/`
- Project dir naming: `pwd` gives `/d/...` on Git Bash; the hook uses `pwd -W` so the `[^a-zA-Z0-9]→-` replacement matches Claude Code's own `D--...` scheme
- Write to a new file (no BEFORE-state) → empty backup so the plugin shows "added"
- Concurrent JSONL appends → atomic O_APPEND on small lines (POSIX guarantee for sub-PIPE_BUF writes)
- UUID generation → `uuidgen` / `python -c uuid` / `/dev/urandom` fallback ladder

### Notes

- Hook is **opt-in** under `.claude/hooks/optional/`. Enable by adding a PreToolUse(Edit|MultiEdit|Write) entry to `settings.json`.
- Complementary to `claude-shadow-commit.sh` — the shadow-commit hook gives you git history; this hook gives you the IDE-plugin-compatible review UX. Both can run simultaneously.
- Cross-platform — works on Linux and macOS too (no Windows-only PowerShell). Git Bash `pwd -W` is detected gracefully.

---

## [1.1.0-alpha] — 2026-04-20

Hook performance + ergonomics back-port from upstream SupProject. No breaking changes to the public surface — all defaults preserve v1.0.0-alpha behavior. Domain-specific SupProject logic (UE5 / Mass / BOM checks on C++ headers) stripped during port; patterns retained.

### Added

- **Log rotation** (1 MB threshold, monthly archive bucket) in `session-stop.sh` and `log-agent.sh`. Archives named `session-log.YYYY-MM.md` / `agent-audit.YYYY-MM.log`. Keeps grep / shadow-commit / statusline fast as the project ages.
- **`summarize_filelist` helper** in `pre-compact.sh` and `session-stop.sh`. Optional `NOISE_RE` regex (default empty = no filter) hides high-churn paths from the compaction dump / session log. Projects with generated file churn (UE5 `__ExternalActors__`, lockfiles, Terraform state) can enable the filter by editing the regex.
- **`validate-bash.sh`** (opt-in) — consolidated replacement for `validate-commit.sh` + `validate-push.sh`. One bash / jq startup per Bash tool call instead of two (~220 ms saved). Both paths preserved: secret-scan + build reminder on `git commit`, protected-branch warning on `git push`.
- **`notify-build-done.sh`** (opt-in) — Windows desktop toast on build / test completion. Parameterized via `BUILD_COMMANDS` env var (default `^$` = no-op until configured). Common presets commented at top of script: npm / cargo / go / make / gradle / mvn / dotnet / pytest / Windows `.bat`.
- **Fast-path early-exit** in `claude-shadow-commit.sh` via configurable `TRACKED_EXTS` array at top of script. Default `(.md)` — safe universal. Projects add languages to taste. Saves ~3s per non-tracked edit.
- **Targeted `git add -- <file>`** in `claude-shadow-commit.sh` when the tool's target file is parseable from stdin (~100 ms vs ~2s for the full allowlist walk). Falls back to the allowlist walk only when stdin is absent / unparseable (defense in depth).
- **Feature-prefixed shadow commits.** `claude-shadow-commit.sh` pulls `Feature:` from `active.md`'s STATUS block and prepends `[Feature] file +X/-Y (+N more)` to each commit subject. Capped at 60 chars with ellipsis.

### Changed

- `session-stop.sh` and `pre-compact.sh` now pipe file lists through `summarize_filelist` instead of dumping raw. Noise filter is off by default; existing output for projects with no churn is unchanged.
- `hooks-reference.md` rewritten: split always-on vs opt-in, added fast-path / targeted-ops / consolidation guidance, documented the log-rotation policy and `tool_response.exit_code` JSON shape.

### Removed

- `validate-commit.sh` and `validate-push.sh` — consolidated into `validate-bash.sh`. Deleted outright (pre-1.0 alpha, no backward-compat promise yet). Update any `settings.json` wirings to call `validate-bash.sh` instead.

### Fixed

- **`notify-build-done.sh` jq fallback now parses `exit_code`.** Previous version of the upstream hook's fallback path (grep/sed without jq) silently returned `exit_code=0`, so every build toast reported OK even when the build failed. The template ships with the fix in place.

---

## [1.0.0-alpha] — 2026-04-19

Initial template, extracted and genericized from an internal application-development project after the 2026-04-18 Claude Integration Refresh. All project-specific references removed; patterns retained.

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
  - Default (13): `sup-session-start`, `sup-design-feature`, `sup-design-review`, `sup-code-review`, `sup-commit`, `sup-pr`, `sup-review-pr`, `sup-release-notes`, `sup-incident`, `sup-architecture-decision`, `sup-tech-debt`, `sup-test`, `sup-build`
  - Optional (7): `sup-shadow-log`, `sup-shadow-reset`, `sup-hook-check`, `sup-test-coverage-delta`, `sup-feature-triage`, `sup-scope-check`, `sup-reverse-document`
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
- Shadow-branch commit workflow is opt-in; skills `sup-shadow-log` and `sup-shadow-reset` live in `skills/optional/`.
