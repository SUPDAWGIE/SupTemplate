---
name: sup-handoff
description: "Prepare a compact handoff and resume prompt on request (\"handoff\", \"prep for /clear\", \"start a new session\", \"wrap this up so I can continue later\") or proactively at a useful boundary in a long task."
argument-hint: "[short-topic-label]"
allowed-tools: Read, Write, Edit, Bash, Grep, Glob
---

When invoked as `/sup-handoff [topic]`:

Also use proactively at a useful boundary in a long task, under
`.claude/docs/context-management.md`. Prepare the record and say why a fresh session would help,
without waiting for the user to notice context pressure. Do not start a new session, clear the
conversation, or stop authorized work just because a handoff is ready. Keep an ongoing creative
comparison together until the chosen direction is clear.

If the argument is a marker path from the `sup-handoff` mod (`extras/claude-mods.md`), read
`references/claude-mod.md` (installed with the mod) before doing anything else. A normal handoff stays in
this chat: it never starts a session or writes a marker.

Goal: the user is about to `/clear` or open a new session. Produce everything a FRESH
session (zero memory of this conversation) needs to continue seamlessly, and give the
user a single line to paste. Bare "continue" fails after a clear — the file is the
memory, so the handoff doc + the paste line are the deliverable.

## 1. Gather the real state (don't guess)

Run these and read the results — base the handoff on facts, not recollection:

```bash
git log --oneline -12 | cat                    # what shipped (grab the commit hashes)
git status --short --branch --untracked-files=all -- <task-paths...>   # MINE vs unrelated
git rev-parse --abbrev-ref HEAD                 # branch
```

- Start at this task's working record. When `production/session-state/active.md` belongs to this task,
  its STATUS block is the spine of the handoff; if it is missing or a sibling's, use the task record.
- If the work touched a running service / build: note its state (up? clean? built?).
- Identify the TOPIC (use `$1` if given, else derive from the current task). Get today's
  date for the filename (`date +%F` is fine here — this runs in the skill, not a workflow).

## 2. Decide WHERE the handoff doc lives (route by TASK, not type)

Handoffs are WORKING docs, so they live in the committed `docs/` tree, NOT in the durable
knowledge base and NOT in gitignored `production/`. `docs/` is task-first: the handoff goes INTO
its task's folder, never a `docs/handoffs/` type folder.

1. **Resolve the task slug** (explicit arg `$1` > the current task in
   `production/session-state/active.md` > the git branch name > ask the user). Never guess
   silently.
2. **Pick the folder:** write `docs/tasks/<slug>/handoff-<YYYY-MM-DD>.md`. If the task folder
   exists (a feature with a `design.md`, or any other `docs/tasks/<slug>/`), drop it there;
   otherwise create `docs/tasks/<slug>/` with a 1-3 line `README.md` (so a paused folder is
   self-describing). Use a descriptive suffix when a folder already has a handoff
   (`handoff-<topic>-<YYYY-MM-DD>.md`).

Frontmatter `status: wip`. The session anchor `production/session-state/active.md` still gets the
pointer line (step 5 below) so a fresh session finds the handoff path.

## 3. Write the SELF-CONTAINED handoff doc

It must stand alone — a fresh Claude with NO conversation history reads ONLY this doc (plus
the files it links) and can continue. Include, in this order:

1. **`>>> START HERE <<<` banner** + one sentence: what this work is and its current line.
2. **DONE + committed this session** — bullet list, each with its **commit hash** and a
   one-line what/why. (Hashes are how the next session verifies — don't paraphrase them away.)
3. **IN-FLIGHT / open items** — what's half-done or awaiting a decision, with the EXACT next
   step for each: uncommitted paths, live background jobs or shared resources held, completed checks,
   prior approvals, and pending decisions as explicit questions. The receiving session verifies this
   state before writing.
4. **Reusable foundation / artifacts** — the tools, scripts, data files, fixtures, masters
   to REUSE (with paths) so the next session doesn't rebuild them.
5. **Gotchas + environment** — the build/git/service state, any traps the next session
   must respect (e.g. "a parallel agent owns X — don't touch", "stage SPECIFIC files,
   not the folder").
6. **Deep-doc links** — links to the canonical docs.

For visual work, include the current editable source and its generator, a small set of approved
reference renders, approved and rejected choices with their reasons, and the next open visual
question. Separate locked choices from experiments, and owner taste approval from technical
verification. Link images directly; prose alone does not preserve a visual target. Record
uncommitted work accurately rather than implying a handoff needs a commit.

Match the length to what a fresh session needs in order to resume: the six items above, filled with
real hashes, paths and next steps, and nothing more. No narrative recap of the session, no
re-explanation of what the linked docs already hold. A bloated handoff spends the fresh session's
context instead of saving it, but never trim a commit hash, a path or an exact next step to hit
brevity. Never put secrets in a handoff.

Frontmatter: `type:`, `status: wip`, `created`/`updated` (today), `tags`. Preserve any BOM on
files that have one (prefer Edit over Write when appending to existing docs).

## 4. Drop the START-HERE pointer into active.md — BELOW the STATUS block

Check that `active.md` belongs to this task first. With parallel sessions a shared filename is not
permission to overwrite another task's anchor: if identity does not match, keep the pointer in the
task's handoff record and leave the anchor alone. Otherwise insert a one-line
`>>> NEXT-SESSION START HERE <<<` pointer immediately AFTER the
`<!-- /STATUS -->` marker of `production/session-state/active.md` — NOT inside the
`<!-- STATUS -->`…`<!-- /STATUS -->` block (between its markers it holds exactly the `Feature:` and
`Task:` lines the statusline parses). Point it at the handoff doc path + the one-line goal,
keep it to ONE physical line, and also refresh the `Feature:`/`Task:` lines inside the STATUS
block.

You do NOT need to delete the previous pointer. The trim hook
(`.claude/hooks/trim-active-state.sh`, run on every SessionStart and Stop) rewrites active.md
down to the STATUS block + the single newest `>>>` line, rotating older pointers to
`production/session-logs/active-archive.YYYY-MM.md` (append-only, local, grep-able). The
SessionStart hook surfaces the newest pointer so the fresh session sees it before reading the
doc. (active.md is gitignored/local — that's fine, it's the live anchor.)

## 5. Print the ready-to-paste resume prompt

End your response with a clearly-fenced block the user copies verbatim into the new
session. Keep it to 2-4 lines: point at the handoff doc, state the goal in one line, and
name the immediate first action. Template:

```
Read <handoff-doc-path> and continue <topic> from there.
Goal: <one line>. First action: <the exact next step>.
Verify <the relevant commit or the uncommitted paths> before resuming; <one gotcha if any>.
```

## 6. Pre-clear hygiene check (surface, don't block)

Before handing off, confirm + REPORT: working tree state (is the session's work committed?),
build/service state, and any dirty files that are NOT this session's (so the user knows
what's safe). If the session's own work is uncommitted, offer to commit it first (don't
clear with the deliverable only in the conversation). Frame the clear as the user's call —
you just make it frictionless.

## Notes

- This is read-mostly + writes 1-2 docs; do NOT spawn a workflow or subagents for it (it's
  a synthesis-of-known-state task, not an investigation).
- If invoked when there's genuinely nothing in flight (clean, nothing half-done), say so and
  produce a minimal "resume = nothing pending; last shipped was X" prompt rather than
  inventing work.
- Generic by design (name = capability, not a specific task).
