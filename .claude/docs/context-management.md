# Context and resumption

**The file is the memory, not the conversation.** Conversations compact or crash; a task record on
disk survives. Write what a fresh session needs, at the moments it becomes true.

## Handoff points

Notice useful handoff points proactively: a long task has reached an approved milestone and the next
phase can resume from a compact record, or accumulated history is causing repeated orientation.
Prepare the task-local handoff and resume prompt with `/sup-handoff`, then say briefly why a fresh
session would help. The owner need not monitor context size. Starting a fresh session or clearing
the current one stays the owner's choice; do not interrupt an active creative comparison or leave a
running operation without an owner.

Every call re-reads the whole context, so a session that runs deep into its window pays for its
history on every step; that is the cost an early handoff saves. When the `sup-handoff` mod is
installed (`extras/claude-mods.md`), it asks the handoff question at a context threshold and carries
the work into a fresh context on a yes. That question is an offer to the owner, not a rule for the
agent.

Fixed context percentages, a mandatory `/clear` per phase, and restarting a task after a fixed number
of attempts are not required. A fresh context needs failure evidence and a changed approach, not a
replay of the same request.

## The task record

Keep a task's decisions, completed work, verification evidence and next action in its existing record
under `docs/tasks/<name>/`. Write at meaningful milestones or before a handoff; do not create a
skeleton or rewrite state after every paragraph. For a multi-section document, write each section to
the file once it is settled, so the conversation only has to hold the section in progress.

For short self-contained tasks the final response and the diff may be enough. For long tasks persist
enough that a fresh session can continue without replaying the conversation: output ownership,
unresolved failures, active background runners and any external state (servers, editors, devices).
Never put secrets in a handoff.

## The session anchor (`active.md`)

`production/session-state/active.md` is an optional, gitignored session anchor. Its
`<!-- STATUS -->` block (two lines, `Feature:` and `Task:`) feeds the statusline; one
`>>> NEXT-SESSION START HERE <<<` pointer line sits BELOW `<!-- /STATUS -->`. The session-start hook
previews it and `trim-active-state.sh` keeps it under 24 KB, archiving overflow to
`production/session-logs/` (never hand-prune it). With parallel sessions, check that the anchor
belongs to your task before updating it; a shared filename is not permission to overwrite another
task's anchor. The task-local record is the fallback and the source of truth.

## Resuming after compaction, crash or handoff

1. Read the identified task record and its remaining requirements.
2. Check actual files, changed inputs, runner state and ownership before continuing.
3. Resume unfinished work. Repeat verification only if changes, stale binaries or uncertain state
   invalidate earlier evidence.

The `pre-compact.sh` hook dumps `active.md`, the modified-file list and WIP task markers into the
conversation before compaction, so the summary keeps the pointer to the record.

## Reading and delegation

Read directly by default. For substantial independent work or a justified independent review,
follow `CLAUDE.md` and the relevant pattern in [`subagent-orchestration.md`](./subagent-orchestration.md).
Do not delegate merely to avoid reading a small file.
