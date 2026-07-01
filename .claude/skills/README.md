# Skills (slash commands)

Slash-command skills for [PROJECT_NAME]. Each skill lives at `.claude/skills/<name>/SKILL.md` and is
invoked as `/<name>`.

## Naming: NO prefix by default (prefix is opt-in)

Template skills are **unprefixed** — the folder name and the `name:` field are plain (`spec`, `commit`,
`design-feature`, …). A prefix is **opt-in**: if you want your skills namespaced (to keep them distinct
from built-in and plugin skills), set a `[SKILL_PREFIX]` and rename every folder + `name:` to
`[SKILL_PREFIX]-<name>`. The `validate-skill-prefix.sh` hook enforces the prefix once you adopt one —
it ships **disabled/relaxed** so the default unprefixed roster is valid out of the box; wire it into
`.claude/settings.json` (with your chosen prefix) only when you opt in.

See [`.claude/docs/skill-authoring.md`](../docs/skill-authoring.md) for the authoring standard — the
load-bearing rule is that `description:` is a **trigger** ("Use when the user wants to…"), never a
process summary; every process step lives in the body.

---

## Default skills

### Design & review

| Skill | Purpose |
|---|---|
| `/spec` | Front door: read context, short interview, ROUTE to the right design skill (writes no doc) |
| `/design-feature` | Design a brand-new (greenfield) feature — question-led, with a folded self-review |
| `/improve` | Design an improvement/rework of an EXISTING system — investigate-first, reviewed |
| `/diagnose` | Investigate a bug → reviewed fix-plan (plan-only by default; lands the fix on request) |
| `/design-review` | Deep multi-perspective review of a design doc via parallel subagents → unified verdict |
| `/code-review` | Review changed/staged code for correctness, safety, naming, performance |
| `/review-pr` | Review a pull request against project standards (read-only; reports findings) |
| `/architecture-decision` | Write an ADR — context, alternatives, consequences |

### Build & ship

| Skill | Purpose |
|---|---|
| `/build` | Run `[BUILD_COMMAND]`; classify and optionally fix the first error |
| `/test` | Run `[TEST_COMMAND]`; summarize pass/fail with failure diagnostics |
| `/commit` | Draft a conventional-commit message from staged changes, commit on confirmation |
| `/pr` | Generate a PR description from the branch diff, open it on confirmation |
| `/release-notes` | Generate release notes from git history since the last tag |

### Ops

| Skill | Purpose |
|---|---|
| `/session-start` | Assemble a context briefing from session state, git status, active work |
| `/handoff` | Context-clear handoff doc + ready-to-paste resume prompt for a fresh session |
| `/incident` | Structured postmortem flow (symptoms → repro → root cause → fix → prevention) |
| `/tech-debt` | Scan, categorize, and prioritize technical debt |

---

## Optional skills

Live in `.claude/skills/optional/`. Move a folder up into `.claude/skills/` to enable it.

| Skill | Purpose |
|---|---|
| `/hook-check` | Verify configured hooks are actually firing (script exists + fire evidence + smoke test) |
| `/shadow-log` | Show recent Claude-shadow commits (requires the shadow-commit hook) |
| `/shadow-reset` | Realign `refs/heads/claude-shadow` with HEAD after a rebase |
| `/test-coverage-delta` | Find recently-changed files without test coverage |
| `/feature-triage` | Audit the feature/design docs by last-touched date |
| `/scope-check` | Detect scope creep in a feature vs its design doc |
| `/reverse-document` | Generate design docs from existing code |

---

## Adding a new skill

1. Copy `_template/SKILL.md` to `<your-name>/SKILL.md`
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
