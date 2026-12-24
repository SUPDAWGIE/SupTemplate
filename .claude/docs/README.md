# `.claude/docs/` — reference-doc spine

Reference docs for [PROJECT_NAME]. These are **read**, not invoked: skills, agents, and rules point
here for canonical guidance. None of them triggers on its own.

---

## Question-engine spine (the interview front)

The mechanics of the question-heavy front half of the dev pipeline. Read by every skill that calls
`AskUserQuestion` (`/sup-spec`, `/sup-design-feature`, `/sup-improve`, `/sup-diagnose`, `/sup-design-review`) and by the
clean-context adversary agents.

| Doc | What it defines |
|---|---|
| [`ask-style.md`](./ask-style.md) | How to ask the owner a real unresolved decision: plain-language trade-off, rounds of up to four with a recommended answer first, look facts up, never re-ask what is decided. |
| [`socratic-loop.md`](./socratic-loop.md) | The per-section batch walk: the 4-state machine (Approve / Edit / Save-as-OQ / Drop), the mandatory edits-log, disk-write cadence. |
| [`interview-depth.md`](./interview-depth.md) | The depth dial (easy / medium / hard): question volume + autonomy + which adversarial passes fire. The depth-independent coverage floor. |
| [`ambiguity-checks.md`](./ambiguity-checks.md) | The content layer: probing frames, the eight ambiguity classes, the forbidden-token (implementation-leak) list, the 3-state finding close. |

---

## Workflow

| Doc | What it defines |
|---|---|
| [`development-workflow.md`](./development-workflow.md) | The lifecycle from request to verified delivery: scope and modes (size, depth, crew, autopilot), entry points, read → intent → design → clarify → contract → task map → implement/verify → review → deliver (blind acceptance). Read the sections the task needs. |
| [`iteration-loops.md`](./iteration-loops.md) | The bounded-loop discipline: declare goal / metric / action / stop-condition up front, end with a one-line receipt. |

---

## Infra reference

| Doc | What it defines |
|---|---|
| [`context-management.md`](./context-management.md) | File-is-memory: proactive handoff points, the task record, the optional `active.md` anchor, resuming after compaction or crash. |
| [`hooks-reference.md`](./hooks-reference.md) | The hook lifecycle: shipped hooks, event reference (SessionStart / PreCompact / Stop / Pre+PostToolUse / SubagentStop), exit codes, authoring a new hook. |
| [`skill-authoring.md`](./skill-authoring.md) | Authoring `.claude/skills/*/SKILL.md`: description-is-a-trigger, test-first skill authoring, the per-skill checklist. |
| [`subagent-orchestration.md`](./subagent-orchestration.md) | Fanning out the Agent tool: file-handoff (brief in, report out) + the durable resume ledger. |
| [`live-tool-orchestration.md`](./live-tool-orchestration.md) | Driving an external live/stateful tool over MCP or CLI: single-driver, verify-don't-trust, persist-before-restart, handback schema. |
| [`multi-pc-workflow.md`](./multi-pc-workflow.md) | Several PCs or people on separate clones: what Git shares and what stays per-PC, the daily routine, the machine-contract change log. |
| [`windows-shell-traps.md`](./windows-shell-traps.md) | Git Bash and PowerShell 5.1 traps that fail quietly on Windows: lost backslashes, BOMs, bare `.bat` names, masked exit codes. |
| [`template-backport.md`](./template-backport.md) | The back-port / forward-port ritual for flowing generic infra improvements between a live project and this template. |
