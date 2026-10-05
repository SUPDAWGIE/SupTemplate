# CLAUDE.md — [PROJECT_NAME]

> [PROJECT_DESCRIPTION]

Loaded on every Claude Code session. Keep it short. Scoped rules auto-load by path; deep references
live in `.claude/docs/`. Read the indices, never snapshot rosters here (they drift).

---

## Read for the task

Use the smallest relevant source set. Do not load an index, a hot cache and a domain page as a
compulsory sequence.

| Need | Source |
|---|---|
| Exact symbol, filename or local edit | Search the named source directly; read nearby code and applicable rules |
| Project decision or an unfamiliar system | `wiki/index.md` and the relevant domain page (or semantic retrieval, if the `ask-vault` extra is enabled); verify runtime claims in code |
| Recent context or task resumption | The task's record in `docs/tasks/<name>/`; `production/session-state/active.md` only when it belongs to this task |
| Feature/design or a multi-step improvement | Relevant sections of [`.claude/docs/development-workflow.md`](.claude/docs/development-workflow.md) |

The always-on invariants live in `.claude/critical-rules.txt` (printed by the session-start hook).
Before writing, read the `.claude/rules/*.md` whose `paths:` match the output. Claude Code loads
scoped rules automatically; other clients (see `AGENTS.md`) must read them explicitly. Do not reread
unchanged rules already available in the session.

## Completion and authorization

Agree or infer the deliverable and its verification boundary from the request. Carry authorized
work through implementation, relevant checks, repair of failures caused by the change, and an honest
completion report. Existing approval persists; do not ask again at each edit, retry or safe local
check. A request for a plan or discussion ends at that artifact; it does not authorize
implementation.

Ask when a missing decision changes scope or intent, or when an action exceeds authorization.
Preserve other tasks' work. Publishing (push, release, deploy), destructive loss of someone else's
uncommitted work, history rewrites and persisted-data/schema version changes require explicit
authorization. A permission denial of a destructive command is project policy, not a glitch: never
route around it through another shell, alias or tool; report it and ask. Owner taste approval stays
distinct from technical validation.

## Execution and model selection

Work in the existing checkout and current branch unless the owner asks for a branch or worktree.
Parallel sessions on one checkout share the working tree and the git index: follow the git
invariants in `.claude/critical-rules.txt`.

Work directly by default. Delegate a substantial independent track that can run alongside useful
local work, or a justified independent review. A deterministic script beats an agent for mechanical
batches. Do not create an agent per phase or enforce a reviewer count.

Independent review is required for high-risk changes (persisted state, concurrency, cross-system
contracts), program-sized designs and explicitly requested deep review. Choose the reviewer for the
failure mode; add another only for an uncovered risk. Keep the blind-acceptance check for
substantial multi-step deliveries. Ordinary low-risk work gets a focused self-review.

Keep the owner's selected model and effort for the main session. For delegation, prefer a
lower-cost capable model for bounded implementation with clear acceptance criteria, and a stronger
one for ambiguous decisions, hard diagnosis or high-risk review. Resolve concrete model IDs from the
current host, not names embedded in shared skills. `crew: light | standard | heavy` describes
workload intent, not a model pin or an agent count. For actual delegation read the relevant pattern
in [`.claude/docs/subagent-orchestration.md`](.claude/docs/subagent-orchestration.md).

## Verification

Choose checks that can observe the changed behavior: build `[BUILD_COMMAND]` and run the affected
tests (`[TEST_COMMAND]`) for code; check references, metadata and realistic behavior for
docs/config. Never weaken a check to conceal a failure. Repeat a check only when changes, failures
or unresolved risks invalidate earlier evidence, not because a phase ended. Report build, automated
tests, runtime checks and owner-only validation separately.

A number or mechanism claim given to the owner, a brief or a record says how it was obtained:
**measured** (by what, when), **inherited** (from where) or **inferred**.

## Project knowledge and artifacts

- `docs/tasks/<name>/` holds a task's brief, design, plan and handoffs; one coherent record, not
  duplicate ledgers. Rules: [`docs/README.md`](docs/README.md), `.claude/rules/repo-layout.md`.
- `wiki/` holds durable knowledge. Fold durable outcomes into their owning page and archive closed
  task records under `docs/_archive/tasks/`.
- When tooling, workflow or verification friction causes retries, blocks evidence or needs a
  workaround, file one short report in `docs/feedback/` at task completion
  ([`docs/feedback/README.md`](docs/feedback/README.md)). Routine successful work needs none.
- `.claude/skills/` is canonical; `.agents/skills/` is its byte-for-byte mirror for other clients.
  After editing a skill run `scripts/sync-agent-skills.sh` (or `.ps1`), then `--check`.
- Notes carry `type`, `status`, `created`, `updated`, `tags` frontmatter. **No em dashes** in wiki
  content.

## Several PCs and users

When several people or PCs work in separate clones, Git is all they share. Never commit a
per-machine value (install paths, credentials, personal agent settings, generated IDE files): use
environment variables and ignored files. A change to a machine contract (a tool location, a
required version) keeps the old behavior working or fails with the exact fix, and gets a line in
the change log of [`.claude/docs/multi-pc-workflow.md`](.claude/docs/multi-pc-workflow.md).

---

## Conventions

- **Language:** [PRIMARY_LANGUAGE]
- **Build:** `[BUILD_COMMAND]` (see `.claude/rules/build.md`)
- **Tests:** `[TEST_COMMAND]` (see `.claude/rules/tests.md`)
- **Log prefix:** `[LOG_CATEGORY_PREFIX]` — namespace all loggers with it.
- **Commits:** conventional-commit style (see `.claude/rules/commits.md`).
- **Repo layout:** working docs in `docs/` (task-first), durable knowledge in `wiki/`, gitignored scratch in `production/`.

## The development flow

`/sup-spec <idea>` resolves an unclear request and routes it (`/sup-design-feature`,
`/sup-improve`, `/sup-diagnose`, `/sup-design-review`). `/sup-autopilot [full|semi|manual]` carries
a task end to end and only changes the approval cadence. The lifecycle is
[`.claude/docs/development-workflow.md`](.claude/docs/development-workflow.md); read the sections
the task needs.

## Agents, skills, hooks

- **Agents:** `.claude/agents/` ([`_index.md`](.claude/agents/_index.md)). Add domain specialists by copying `_template.md`.
- **Skills:** `.claude/skills/` ([`README.md`](.claude/skills/README.md)). Prefix `[SKILL_PREFIX]` (default `sup-`).
- **Hooks:** `.claude/hooks/`, wired in `.claude/settings.json` ([`hooks-reference.md`](.claude/docs/hooks-reference.md)).
- **Reference docs:** `.claude/docs/` ([`README.md`](.claude/docs/README.md)).
- **Other clients:** [`AGENTS.md`](AGENTS.md), `.agents/skills/`, `.codex/` ([`.codex/README.md`](.codex/README.md)).

## Context and resumption

Keep a long task's decisions, evidence and next action in its `docs/tasks/<name>/` record at
meaningful milestones. At a useful boundary prepare a handoff with `/sup-handoff`; the owner decides
whether to start a fresh session. Details: [`.claude/docs/context-management.md`](.claude/docs/context-management.md).
Persistent per-project memory lives in the user-scoped Claude directory (see `memory/README.md`).

## Opt-in extras

See [`extras/README.md`](extras/README.md) (Obsidian wiki plugin, shadow-branch commits, MCP wiring,
semantic vault search, run dashboard). Enable with `./scripts/enable-extra.sh <name>`.
