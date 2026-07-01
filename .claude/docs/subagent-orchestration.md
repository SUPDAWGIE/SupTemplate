# Subagent Orchestration — file-handoff + durable ledger

For skills that dispatch the **Agent tool** to fan out work across several subagents
(`/sup-design-review`, `/sup-improve`, and any future orchestrator). Two patterns; apply both whenever a
skill launches 2+ subagents.

## Pattern 1 — file handoff (brief in, report out)

The controller's context is the scarce resource. Do NOT paste a shared brief into N dispatch
prompts, and do NOT let N full reports flood back inline.

- **Brief once, pass the path.** Write the shared context bundle to ONE scratch file
  (`<scratch>/<slug>/brief.md`), then give each subagent that PATH plus its specific mandate.
  Pasting a 2000-word brief into 5 prompts is 5x the cost of writing it once; the agents read
  the file themselves.
- **Reports out to files.** Instruct each subagent to WRITE its full report to
  `<scratch>/<slug>/report-<role>.md` and RETURN only a 3-line summary + that path. The
  controller then reads the report files it needs to synthesize — full reviews live on disk,
  not in the controller window.
- **Where:** the session scratchpad for ephemeral runs; the task folder
  (`docs/tasks/<slug>/_review/`) when the reports are worth keeping with the design.

## Pattern 2 — durable ledger (crash never re-runs done work)

Keep a `progress.md` next to the brief. Before dispatching, list every unit; update each as it
finishes. A crash, `/clear`, or compaction mid-fan-out then costs nothing: re-read the ledger
and re-dispatch ONLY the unfinished units.

```markdown
# <slug> review — ledger
brief: <scratch>/<slug>/brief.md   (written: yes)
- [x] software-architect  -> report-architect.md      DONE
- [x] test-automation     -> report-tests.md          DONE
- [ ] build-debugger      -> (pending)
- [ ] pragmatist          -> (pending)
synthesis: (not started)
```

Rules: write the ledger BEFORE the first dispatch; mark a unit DONE only after its report file
exists; on resume, trust the ledger over memory and skip DONE units. Clean up the scratch dir
when the synthesis is delivered (unless the reports were filed into the task folder).

## Why (the evidence)

Pasting briefs/reports through the controller is the default and it silently (a) burns context
proportional to fan-out width and (b) loses all in-flight work on any disruption. File-handoff
bounds the controller cost to brief×1 + N short summaries; the ledger makes the fan-out
resumable. Both are cheap to add and compound on every multi-agent run.
