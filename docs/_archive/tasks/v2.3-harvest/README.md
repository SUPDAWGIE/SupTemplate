---
type: meta
status: shipped
created: 2026-10-05
updated: 2026-10-05
tags: [back-port, forward-port, template, codex, autopilot]
---

# Template 2.3.0-alpha: harvest SupProject (2026-07-20 → 2026-10-05), then sync SupBrain

## Original brief (owner, 2026-10-05, translated from Ukrainian)

> We have our template, which we made inspired by this project (SupProject). Since then there have
> been many changes in our project. We also added new skills, like autopilot. I think we need to
> actualize the template and update the project that uses this template. Look at what is there and
> what we can add, to update that other project. Template: `D:\Development\Projects\SupTemplate`.
> Project: `D:\Development\Projects\SupBrain`. Analyse and proceed; go fully automatic.

Mode: `/sup-autopilot full`. Assumptions below are recorded instead of asked.

Started in a SupProject session; SupProject's work-claims hook refuses writes into sibling
repositories (owner decision 2026-10-01: they have their own sessions), so the session moved its
working directory into SupTemplate to write here, and later into SupBrain.

## Requirements

| ID | Requirement | Status |
|---|---|---|
| R1 | Template gains the generic infra improvements SupProject accrued since template 2.2.0 | done (2.3.0) |
| R2 | New generic skills (autopilot and peers) land in the template | done |
| R3 | Template stays domain-neutral: no UE5/game payload, placeholders intact, `find-placeholders` clean on a fresh init | done (fresh-init smoke, leak grep) |
| R4 | CHANGELOG entry with a complete `### Files` list, version bump | done (2.3.0, 2.3.1, 2.3.2) |
| R5 | SupBrain forward-ported to the new template version, its own customizations preserved | done (SupBrain at 2.3.2-alpha) |
| R6 | Other sessions' and the owner's uncommitted work in both repos preserved | done (owner content untouched, Codex import backed up) |

## Assumptions (full mode)

- A1. Version `2.3.0-alpha` (MINOR: new capabilities, no breaking removal).
- A2. Commits are local in both repos, by exact pathspec. **No push** (publishing is the owner's call).
- A3. The untracked `.agents/`, `.codex/`, `AGENTS.md` in both repos (dated 2026-08-09) are a naive
  Codex auto-import: `.Codex/...` paths that do not exist, absolute hook paths, bare `bash` (resolves
  to WSL on Windows). They are replaced by the SupProject design (portable `AGENTS.md` pointer,
  byte-mirror `.agents/skills/`, `.codex/agents/*.toml` generated from `.claude/agents/`). Originals
  are backed up first to `production/backups/codex-import-2026-08-09/` (gitignored, recoverable).
- A4. Codex hooks are NOT shipped: SupProject records them as unverified on Codex Desktop
  (`.codex/README.md` there). Rules carry the safety; hooks stay a Claude Code feature.
- A5. `work_claims.py` (2.1k lines, UE-editor coupled, Codex Desktop admission still failing) is
  not ported this release. Its generic part, shared-checkout git safety, lands as critical rules.
- A6. Run dashboard ports as an opt-in extra (`extras/run-dashboard/`); `/sup-autopilot` mentions it
  as optional. Env var renamed `RUN_DASHBOARD_ID` (no project prefix in code: placeholders are not
  substituted in `.py`).
- A7. SupProject-only skills stay there: UE/editor, art pipelines, studio voice, `sup-vision`
  (external API), `sup-video-review` (tool-heavy), `sup-scripts-audit` (Scripts/ catalog),
  `context-audit` (third-party, Russian).

## Plan

| Wave | Output (exact owner) | Evidence |
|---|---|---|
| W1 spine (main session) | `CLAUDE.md`, `AGENTS.md`, `critical-rules.txt`, `docs/context-management.md`, `docs/development-workflow.md`, `docs/template-backport.md`, `docs/README.md`, `sup-autopilot`, `sup-handoff`, `docs/feedback/README.md`, Codex mirror + sync scripts, `extras/run-dashboard*` | placeholder scan, mirror `--check` |
| W2a skills (delegate) | the design/ship skills + optional hook/checkpoint skills | skill frontmatter + no domain leakage grep |
| W2b agents + docs + rules (delegate) | 6 agents, remaining `.claude/docs/*`, `rules/docs.md`, `rules/repo-layout.md`, `rules/tests.md`, ELI5 style | leakage grep |
| W2c hooks (delegate) | `.claude/hooks/*.sh`, `settings.json` wiring, `hooks-reference.md` | `bash -n` + stdin smoke tests |
| W3 release | `CHANGELOG.md`, `template-version.txt`, README/START_HERE touch-ups | fresh-init smoke in a scratch copy |
| W4 SupBrain sync | SupBrain infra files only | sync skill walk 2.1.1 → 2.3.0, its hooks smoke |
| W5 blind acceptance | none (read-only) | verdict per R1..R6 |

## Progress

- 2026-10-05: analysis done (reads only, from the SupProject session). Diff sizes per shared file
  measured: every shared doc/skill/agent/hook diverged; `subagent-orchestration.md` 2.5 KB → 27.5 KB,
  `rules/tests.md` 3.3 KB → 29 KB (mostly UE content), `context-management.md` 5.5 KB → 2.3 KB
  (deliberate compaction in SupProject).
- 2026-10-05 W1–W3 done. Delegated tracks (inherited from their reports, spot-checked by reading):
  skills (12 files), agents/docs/rules (18), hooks (5; smoke-tested on scratch copies), run-dashboard
  extra (60 unit tests, `unittest discover`, measured by the worker). Main session measured:
  `sync-agent-skills.sh` and `.ps1` produce byte-identical mirrors (cross `--check` exit 0, repair
  path exercised); generated TOML parses (`tomllib`); fresh `init.sh` in a scratch copy exits 0,
  `find-placeholders.sh` clean, mirrors in sync after init, session-start prints the rules.
  Released as `2.3.0-alpha` (local commit, not pushed).
- 2026-10-05 W4 SupBrain: 3-way merge (base = template@6a3b42e with SupBrain's placeholder values,
  theirs = 2.3.0) → 15 new, 38 take-theirs (instance copy equal to the substituted base), 5 clean
  merges, 1 conflict (`_template.md`: SupBrain's commented-out `name:` fix won and was back-ported
  as 2.3.1-alpha with a session-start continuation-line fix). `CLAUDE.md`, `AGENTS.md`,
  `critical-rules.txt`, `docs/README.md` merged by hand. `extras/ask-vault/` deliberately not copied
  (SupBrain runs the installed origin at `scripts/ask_vault/`).
- 2026-10-05 W5 blind acceptance (clean-context checker, measured by its own runs: fresh init exit 0,
  `find-placeholders` 0, mirrors `--check` 0 in both repos, TOML parses, CHANGELOG Files lists match
  the commits): ACCEPT WITH FIXES. Fixed as 2.3.2-alpha: settings `deny` for the destructive git
  forms, skill scaffold renamed to `SKILL.md.template`, mirror-link note in `AGENTS.md`, init hints.
  Recorded as not ported: `run_project_hook.py`. SupBrain forward-ported to 2.3.2 (plus a local BEL
  fix in `sup-course-video`).
- Open, owner's call: at 19:26 something (most likely Codex Desktop opening SupBrain) re-created the
  untracked `.codex/hooks.json` + `.codex/hooks/` auto-import with absolute paths and bare `bash`.
  Left untouched. Options: gitignore those two paths in instances, or turn off the client's import.

