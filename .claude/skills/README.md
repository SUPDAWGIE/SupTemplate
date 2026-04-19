# Skills (slash commands)

Slash-command skills for [PROJECT_NAME]. Each skill lives at `.claude/skills/<name>/SKILL.md` and is invoked as `/<name>`.

---

## Default skills (13)

### Core workflow

| Skill | Purpose |
|---|---|
| `/session-start` | Assemble a context briefing from session state, git status, active features, recent changes |
| `/design-feature` | Design a new feature with immediate self-review |
| `/design-review` | Multi-perspective design review using parallel subagents |
| `/architecture-decision` | Create an ADR (Architecture Decision Record) |

### Code quality

| Skill | Purpose |
|---|---|
| `/code-review` | Review changed files for correctness, security, performance, tests |
| `/tech-debt` | Scan, categorize, prioritize technical debt |
| `/incident` | Structured postmortem flow (symptoms → repro → root cause → fix → prevention) |

### Git & shipping

| Skill | Purpose |
|---|---|
| `/commit` | Draft a conventional commit message from staged changes |
| `/pr` | Generate a PR description from the branch diff |
| `/review-pr` | Review a pull request against project standards |
| `/release-notes` | Generate release notes from git history |

### Runners

| Skill | Purpose |
|---|---|
| `/test` | Run the test suite (per `.claude/rules/build.md`) |
| `/build` | Run the build (per `.claude/rules/build.md`) |

---

## Optional skills (7)

Live in `.claude/skills/optional/`. Move to `.claude/skills/` to enable.

| Skill | Purpose |
|---|---|
| `/shadow-log` | Show recent Claude-shadow commits (requires `claude-shadow-commit.sh` hook) |
| `/shadow-reset` | Realign `refs/heads/claude-shadow` with HEAD after rebase |
| `/hook-check` | Verify configured hooks are actually firing |
| `/test-coverage-delta` | Find recently-changed files without test coverage |
| `/feature-triage` | Audit `wiki/features/` by last-touched date |
| `/scope-check` | Detect scope creep in a feature vs its design doc |
| `/reverse-document` | Generate design docs from existing code |

---

## Adding a new skill

1. Copy `_template/SKILL.md` to `<your-name>/SKILL.md`
2. Fill in frontmatter (`name`, `description`, `argument-hint`, `allowed-tools`)
3. Write phased steps in the body
4. Add an entry to this README
5. (Optional) Provide supporting scripts alongside `SKILL.md`

---

## Frontmatter reference

```yaml
---
name: skill-name                      # Must match folder name
description: "What this skill does"   # Shown in /help and to orchestrator
argument-hint: "[optional arg]"       # Displayed after the skill name in completions
allowed-tools: Read, Grep, Glob, Bash # Whitelist; keep minimal
---
```

---

## Design principles

- **One skill, one job.** Skills that do 3 things are 3 skills.
- **Phase the work.** Break into numbered phases so partial progress is clear.
- **Write output that Claude acts on.** Prefer directives ("Read X, then Y") over narration.
- **Guard against missing inputs.** Check for required files/directories before proceeding.
- **Prefer existing tools.** Don't reinvent workflows that a built-in tool already provides.
