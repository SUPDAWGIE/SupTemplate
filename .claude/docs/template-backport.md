# Template Back-Port Ritual

This repo is a **generic project template**: a domain-neutral, language-neutral Claude Code starter.
A downstream project is a copy of this template with its own `[PROJECT_NAME]`, agents, skills, and
rules filled in. Over time the downstream project's `.claude/` accrues infra improvements (better
hooks, sharper agents, new generic skills). When an improvement is NOT project-specific, it should
flow **back** to this template so future projects get it by default.

The ritual runs in both directions:

- **Back-port (project -> template):** harvest a generic improvement made in a live project into this
  template. Strip everything project-specific; keep the reusable pattern behind a configurable knob
  with a safe no-op default.
- **Forward-port (template -> project):** pull a template improvement into an existing downstream
  project. Same de-specialization discipline in reverse: take the generic version, then re-attach the
  project's own domain payload.

## CHANGELOG `### Files` discipline (required from 2.1.0 on)

Every `CHANGELOG.md` entry from **2.1.0 onward MUST carry a `### Files` subsection** listing every
template file the entry touched — each bullet a backtick-quoted repo-relative path with a disposition
(`new` / `modified` / `removed` / `renamed`). That list is the machine-readable contract the
`/sup-template-sync` skill walks to forward-port the entry into a live project: it applies exactly
the declared files, semantically. An entry with no `### Files` list forces the sync skill to STOP and
fall back to the manual ritual (`docs/guide/back-port-from-upstream.md`), because it can't guess the
file set. Entries before 2.1.0 predate the discipline and are expected to lack it.

## When to Back-Port

Monthly, or immediately after a significant improvement to hooks / agents / skills / rules / docs that
is NOT project-specific.

## What to Back-Port (the generic-vs-specific test)

The test for every file: **would this help a project in a completely different domain, unchanged (or
with a config knob flipped)?** If yes, it back-ports. If it encodes a domain fact (a specific language,
framework, file layout, naming convention, or build tool), it stays in the project.

| Project piece | Back-port? | How to genericize |
|---|---|---|
| `.claude/hooks/session-start.sh`, `session-stop.sh`, `pre-compact.sh`, `log-agent.sh` | Yes | Generic patterns; move any project-specific filter (e.g. a noise/churn regex) behind an env knob defaulting to a no-op (empty / `^$`) |
| A build/test-notify hook | Yes | Parameterize the matched commands (`BUILD_COMMANDS` default `^$` = no-op) so it matches nothing until configured |
| A file-history / checkpoint hook | Yes | Generic; parameterize the tracked extensions (`TRACKED_EXTS`) |
| A bash-command validator (protected-branch / secret warnings) | Yes | Keep the protected-branch + secret checks; strip any language-specific validation (e.g. a source-file encoding check) |
| A language- or framework-specific validator hook | No | Domain-specific; lives in the project only |
| `.claude/agents/` | Only generic | `software-architect`, `build-debugger`, `test-automation`, `llm-ai-specialist` back-port. The clean-context design readers port too. Domain specialists stay in the project |
| `.claude/rules/` | Only generic | Generic rules (`commits.md`, `build.md`, `docs.md`, `tests.md`) back-port; language/framework rules stay |
| `.claude/skills/` | Only generic subset | Generic workflow skills (`sup-design-feature`, `sup-design-review`, `sup-code-review`, `sup-commit`, `sup-pr`, `sup-review-pr`, `sup-incident`, `sup-release-notes`, `sup-tech-debt`, `sup-hook-check`, `sup-build`, `sup-test`, plus the question-engine skills `sup-spec` / `sup-improve` / `sup-diagnose` and the delivery drivers `sup-autopilot` / `sup-handoff`) back-port. Domain scaffolds stay |
| `.claude/docs/*.md` (this spine) | Yes | Generic Claude Code workflow guidance; strip project references |
| `.claude/output-styles/*.md` | Yes | Strip project-specific references |
| `CLAUDE.md` / `AGENTS.md` policy sections | Only the generic policy | Completion/authorization, delegation and model selection, verification, provenance and multi-PC rules port; domain invariants, engine paths and build commands stay (the template keeps `[BUILD_COMMAND]` etc.) |
| `.claude/critical-rules.txt` | Only generic invariants | Shared-checkout git safety ports; domain invariants stay. On forward-port never overwrite the project's own rules |
| `.agents/skills/`, `.codex/agents/*.toml` | Never directly | Generated mirrors: port the canonical `.claude/` file, then run `scripts/sync-agent-skills.sh` on each side |
| `docs/feedback/README.md` (the field-report channel) | Yes | Strip the project's report classes that name its tools (e.g. an editor lease); keep the round discipline |
| Project tooling (`Tools/`, `Scripts/`) | Only as an opt-in extra | Package under `extras/<name>/` with an `extras/<name>.md` enable guide; remove project names, project env-var prefixes and UI-language strings |

## How to Back-Port

1. Invoke `llm-ai-specialist` with a brief like:
   > "Back-port today's hook improvements from `<project>/.claude/` to this template's `.claude/`.
   > Strip anything project-specific and keep the patterns behind configurable knobs (`NOISE_RE`,
   > `TRACKED_EXTS`, `BUILD_COMMANDS`, `PROTECTED_BRANCHES`) with safe no-op defaults. Update
   > `hooks-reference.md`, bump `template-version.txt`, prepend a CHANGELOG entry."
2. Review the diff in the template.
3. Syntax-check any shell scripts: `bash -n .claude/hooks/**/*.sh`.
4. Bump `template-version.txt` (semver: PATCH for fixes, MINOR for new capabilities, MAJOR for
   breaking changes).
5. Prepend a CHANGELOG entry under a new version heading with Added / Changed / Removed / Fixed
   sections.
6. Run `scripts/sync-agent-skills.sh` if a skill or agent changed, then `scripts/find-placeholders.sh`
   on a fresh-init scratch copy (the template itself is expected to carry its placeholders).
7. **Check what becomes public.** Find out whether the template's remote is public (an unauthenticated
   request to its hosting API answers 200). If it is, grep the outgoing diff for private project names,
   personal paths, e-mail addresses and internal links before you push.
8. Commit in the template by exact pathspec (`git commit -F - -- <file>...`), never `git add -A`.

## How to Forward-Port (template update into a live project)

1. Diff the template file against the project's copy.
2. Take the generic template version.
3. Re-attach the project's domain payload (its noise regex, its tracked extensions, its build
   command, its specialist routing) — the knobs the back-port left as no-op defaults.
4. Re-run the project's own tests/hooks to confirm nothing regressed.

## Automation

Consider a monthly scheduled invocation of `llm-ai-specialist` for an auto-diff and
back-port-proposal pass between a project and this template.
