# Skills (slash commands)

Slash-command skills for [PROJECT_NAME]. Each skill lives at `.claude/skills/<name>/SKILL.md` and is
invoked as `/<name>`.

## Naming: the `sup-` prefix

Skills carry the `sup-` prefix: the folder name and the `name:` field match (`sup-spec`, `sup-commit`,
`sup-design-feature`, …), so they stay distinct from built-in and plugin skills. The prefix is set via
`[SKILL_PREFIX]` (default `sup-`) at init, and the `validate-skill-prefix.sh` hook enforces it: a new
`SKILL.md` whose `name:` lacks the prefix gets a nudge. To use a different prefix, set `[SKILL_PREFIX]`
and rename every folder + `name:` to match; set it empty for no prefix (the hook no-ops when empty).

See [`.claude/docs/skill-authoring.md`](../docs/skill-authoring.md) for the authoring standard — the
load-bearing rule is that `description:` is a **trigger** ("Use when the user wants to…"), never a
process summary; every process step lives in the body.

---

## Default skills

### Design & review

| Skill | Purpose |
|---|---|
| `/sup-spec` | Front door: read only the grounding context, ask what changes the route, ROUTE to the right skill (writes no doc) |
| `/sup-design-feature` | Design a brand-new (greenfield) feature — verbatim brief + requirements manifest, review matched to risk |
| `/sup-improve` | Design an improvement/rework of an EXISTING system — investigate-first, contracts preserved, review matched to risk |
| `/sup-diagnose` | Investigate a bug → fix-plan (plan-only by default; lands the fix with regression evidence on request) |
| `/sup-design-review` | Independent deep review of a design doc: the paraphrase check plus reviewers picked per risk → unified verdict |
| `/sup-code-review` | Review code: trace design behaviors to code, then correctness/safety/perf checks → mandatory verdict |
| `/sup-review-pr` | Review a pull request against project standards (read-only; reports findings) |
| `/sup-architecture-decision` | Write an ADR — context, alternatives, consequences |

### Build & ship

| Skill | Purpose |
|---|---|
| `/sup-build` | Run `[BUILD_COMMAND]` for the target the code runs in; classify and fix the first error when asked |
| `/sup-test` | Run `[TEST_COMMAND]` scoped to the change; summarize pass/fail (zero tests run is not a pass) |
| `/sup-commit` | Commit this task's exact files by pathspec (shared-index safe) with a conventional message, on confirmation |
| `/sup-pr` | Generate a PR description from the branch diff, push + open it on explicit confirmation |
| `/sup-release-notes` | Generate release notes from git history since the last tag |

### Ops

| Skill | Purpose |
|---|---|
| `/sup-session-start` | Assemble a context briefing from session state, git status, active work |
| `/sup-autopilot` | Carry a task end to end (design → implement → verify → deliver) in `full` / `semi` / `manual` mode; changes approval cadence only |
| `/sup-handoff` | Compact task-local handoff + ready-to-paste resume prompt, on request or proactively at a useful boundary |
| `/sup-incident` | Structured postmortem flow (symptoms → repro → root cause → fix → prevention) |
| `/sup-tech-debt` | Scan, categorize, and prioritize technical debt |
| `/sup-template-sync` | Forward-port template updates into this project — apply each CHANGELOG entry newer than `template-version.txt`, semantically (preserving placeholders + renamed prefix) |

---

## Optional skills

Live in `.claude/skills/optional/`. Move a folder up into `.claude/skills/` to enable it.

| Skill | Purpose |
|---|---|
| `/sup-hook-check` | Verify configured hooks are actually firing (script exists + fire evidence + smoke test) |
| `/sup-claude-checkpoint-doctor` | Audit the `claude-checkpoint.sh` file-history hook: wiring, shim target, sandboxed smoke + parallel-append test, retention |
| `/sup-shadow-log` | Show recent Claude-shadow commits (requires the shadow-commit hook) |
| `/sup-shadow-reset` | Realign `refs/heads/claude-shadow` with HEAD after a rebase |
| `/sup-test-coverage-delta` | Find recently-changed files without test coverage |
| `/sup-feature-triage` | Audit the feature/design docs by last-touched date |
| `/sup-scope-check` | Detect scope creep in a feature vs its design doc |
| `/sup-reverse-document` | Generate design docs from existing code |

---

## Adding a new skill

1. Copy `_template/SKILL.md.template` to `<your-name>/SKILL.md` (the `.template` suffix keeps the scaffold from registering as a live skill)
2. Fill in frontmatter (`name`, `description`, `argument-hint`, `allowed-tools`) — the `description`
   must be a **trigger**, not a process summary (see the authoring standard)
3. Write phased steps in the body — every process step lives here, not in the description
4. Add an entry to the roster table above
5. (Optional) Provide supporting scripts alongside `SKILL.md`
6. If you've adopted `[SKILL_PREFIX]`, name the folder and `name:` `[SKILL_PREFIX]-<your-name>`

---

## Frontmatter reference

```yaml
---
name: skill-name                      # Must match the folder name (+ [SKILL_PREFIX] if opted in)
description: "Use when the user wants to …"   # A TRIGGER, not a process summary (see skill-authoring.md)
argument-hint: "[optional arg]"       # Displayed after the skill name in completions
allowed-tools: Read, Grep, Glob, Bash # Whitelist; keep minimal
---
```

---

## Design principles

- **`description:` is a trigger.** It answers "should the model OPEN this skill now?" — not "what does it do?". Full rule in [`.claude/docs/skill-authoring.md`](../docs/skill-authoring.md).
- **One skill, one job.** Skills that do 3 things are 3 skills.
- **Phase the work.** Break into numbered phases so partial progress is clear.
- **Write output that Claude acts on.** Prefer directives ("Read X, then Y") over narration.
- **Guard against missing inputs.** Check for required files/directories before proceeding.
- **Prefer existing tools.** Don't reinvent workflows a built-in tool already provides.
