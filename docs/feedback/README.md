---
type: reference
status: active
created: 2026-10-05
updated: 2026-10-05
tags: [feedback, field-reports, workflow, process]
---

# Field reports (qualitative feedback from working sessions)

One channel for what numbers cannot show: where the workflow, the tooling or verification was
smooth, confusing or in the way, straight from the sessions that lived under it. It sits at the top
of `docs/`, not inside a task folder, because the reporting habit outlives any one task.

## When to file

File proactively at task completion or handoff when tooling, workflow or verification problems
caused retries, blocked evidence or required a workaround. Do not wait for the owner to ask.
Routine successful sessions need no report. Keep detailed evidence in the task record and link it
from one short entry. Separate already-fixed problems from open follow-ups. Reporting does not
authorize implementing the wishes.

Design and spec sessions file too: where they had to derive something that should have been written
down, which question did the real work, which document they read and still had to ask about, what
they wrote as fact that was actually inference.

## How to file

Write ONE new file, never edit somebody else's, and keep it under ~40 lines:

```
docs/feedback/<YYYY-MM-DD>-<your-slug>.md
```

**A report that carries `processed:` is closed**, even your own. A processing round reads only the
unprocessed set, so an append to a stamped file is invisible. New signal after a round is a new
file. Commit only when authorized, by that file's exact pathspec.

```markdown
---
date: <YYYY-MM-DD>
session: <slug>
kind: [workflow, verify]        # one or more of the classes below
rounds_lost: <n>                # verify/debug rounds a better tool would have saved
---

## Smooth (one line each)

## Friction (be exact)
- <what happened> · <the exact command / message / exit code> · <what you expected instead>
- anything you WORKED AROUND instead of doing the documented way, and why

## What cost me rounds
- <the wrong hypothesis> · <which probe finally settled it>

## What I could NOT verify automatically, and why

## Wishes (one line each, optional)
```

## Classes (`kind:`)

| kind | about |
|---|---|
| `workflow` | the task loop: briefs, reading order, gates, review rounds, commit conventions |
| `verify` | the verify / diagnose / fix cycle: rounds lost, probes, what needed a human or a device |
| `design` | the design pipeline: routing, interview depth, the clarify / critic pass, inferences recorded as facts |
| `tooling` | a script, hook or external tool: wrong exit codes, confusing messages, missing flags |

One report may carry several kinds. Do not split a session into several files.

## Rules for reporters

- **Facts over politeness.** A confusing message reported bluntly beats "everything was fine".
- **Exact strings and exit codes** wherever you have them.
- **Say when you bypassed the system** and why. Bypasses are the most valuable signal, never a
  confession.
- **Read the folder first.** "+1 `<report>`: <your angle>" in your own file beats duplicating a
  known finding.

## Processing rounds

The session-start hook prints the count of unprocessed reports; a round is due at 8 or more
(`FEEDBACK_ROUND_THRESHOLD`). A round reads the unprocessed set, produces an improvement plan, files
the durable outcomes into their real homes (a rule, a wiki page, a script, a skill) and appends
`processed: <YYYY-MM-DD>` to each report's frontmatter. Reports are raw signal, not the record of a
decision.

**A round's first job is to refute the themes it is handed, not to file them.** Read the file each
theme is about to be written into before writing it, and run `git log -5 -- <path>` before writing
"X still does Y" into any rule. Count instances honestly: one defect seen from three angles is one
instance.

**A round also weighs the always-loaded rules corpus** (`wc -w .claude/rules/*.md`). If it grew
since the last round, the plan carries one compaction item for the heaviest file, and the round's own
rule edits add no net words (recipes go to wiki pages).

"Verified by reading, not by running" and "inherited from the report, not re-measured" are
legitimate outcomes; name them in the round's plan so they are not mistaken for coverage.

If nobody runs a round, nothing blocks: the count keeps rising and the banner keeps showing it. A
channel that halts work when nobody reads it gets abandoned rather than obeyed.
