# When the sup-handoff mod runs you

Read this only when the skill's argument is a marker path under
`production/session-state/handoff/`. The `sup-handoff` mod (a Claude Code plugin,
`tools/claude-mods/plugins/sup-handoff/`) runs the skill with that one argument. "Section N" below
means the numbered sections of `SKILL.md`.

The marker's name says how the work goes on:

- `production/session-state/handoff/<session-id>.session.path` (the default target): in a new
  session that you start, leaving this one as it is for the owner to read.
- `production/session-state/handoff/<session-id>.path` (target `clear`, set with
  `/sup-handoff-target clear`): here, after the mod clears the context.

A new session is started only in this mod-run `.session.path` branch, never on a manual
`/sup-handoff`.

The argument is not a topic label: resolve the task and topic as section 2 says, skipping the
argument. Where that leaves the slug unresolved, take it from the active task record (the
`docs/tasks/<slug>/` folder this session has been writing, or the `Feature:`/`Task:` lines of
`production/session-state/active.md` when it belongs to this task). If it is still unclear, ask with
the AskUserQuestion tool inside this turn. Never end the turn on a plain question: the mod cancels a
handoff turn that ends without the marker.

Then:

1. Write the handoff into the task record as sections 1 to 4 say.
2. In its gotchas and environment part, include the uncommitted files this session changed
   (`git status --short`, telling them from other sessions' files), every subagent and every
   background job still running, with how to check or stop it and where its result will be, and the
   run-dashboard run ID this session updates, if any (`tools/run_dashboard/run_state.py`), so the
   next context keeps updating the same run.
3. Only for a `.session.path` marker, in this order:
   a. **Session chain.** Read this session with `mcp__ccd_session_mgmt__get_session` and `"self"`
      (its desktop-app id `local_…` and title; load the ccd tools with ToolSearch
      `select:mcp__ccd_session_mgmt__get_session,mcp__ccd_session__start_session` when they are
      deferred). Give the handoff doc a section `## Session chain`: a numbered list, one row per
      session of this task, `N. <CCD session id> · <Claude session id> · <title> · <YYYY-MM-DD>`.
      The Claude session id of this session is the marker's file name up to its first dot. Copy the
      earlier rows from the previous handoff doc of this task, if one exists, then append this
      session's row as the next number N. Without the tool, write `none` for the CCD id.
   b. **Cancelled?** If `production/session-state/handoff/<session-id>.cancel` exists, the owner
      cancelled with `/sup-handoff-now cancel`: skip c, write the marker (step 4) with
      `new-session: none (cancelled)`, and keep working here as before.
   c. **Start the new session** with `mcp__ccd_session__start_session`, after checking the cancel
      file of b once more. Pass `initiation "user_asked"` (the owner asked for it: by answering
      «Передати» to a question that names a new session, by typing `/sup-handoff-now`, or by turning
      on `/sup-handoff-auto`; this branch runs only on one of these), `context "fresh"`,
      `use_worktree false`, `title` `<task title> · <N+1>`, a short `name` (`<slug>-<N+1>`), a
      `background` of at least 80 characters (that the owner handed this work to a new session, which
      task, and that session N stays open for reading), and a `prompt` of these lines, in order:
      - when the handoff names a run-dashboard run: `Before anything else, make this session the run's owner: python tools/run_dashboard/run_state.py adopt --run <run id>`
        (leave the line out when `run_state.py --help` lists no `adopt`).
      - per subagent or background job still running: `Still running in the previous session at the handoff: <what>. No message about it will come here; check it with <how>, its result will be at <where>.`
      - `Read <handoff doc path> and continue the work.`
      - `Earlier sessions of this task are listed in the "Session chain" section of <handoff doc path>: read one with mcp__ccd_session_mgmt__list_events (its CCD id) or from its transcript ~/.claude/projects/<project dir>/<Claude session id>.jsonl.`
      - last, only when `production/session-state/handoff/<session-id>.note.txt` exists and is not
        blank: `The owner's note, sent with /sup-handoff-now: <its text, verbatim>`.
   d. Go on to step 4; its second line is `new-session: <the id start_session returned>`, which has
      the form `local_` followed by letters, digits and dashes (the mod takes nothing else for a
      started session). When the tool is missing (a plain terminal) or refuses the start, write
      `new-session: none (<the reason, short>)`: the mod then clears the context here and continues
      the work in it.
   e. **After a start, this session is done.** In this turn, after the marker, and on any later turn
      here (the app wakes this session when the new one ends a turn), answer only
      `Роботу продовжено в сесії <name>.`: it does not resume the work and writes no files. If the
      owner asks this session something in their own words, answer it read-only. The one exception:
      after the mod reported that the outcome is unclear, the owner may write «продовжуй» here; then
      resume the work in this session.
4. Write the marker last: the handoff's repo-relative path, alone on one line, into the marker file
   exactly as named (create its folder). Nothing else goes into that file, except the
   `new-session:` second line of a `.session.path` marker (steps 3b and 3d).
5. Do not clear or end the session yourself, and do not stop to ask the owner or offer a commit.
   After this turn the mod either reports that the work went on in the new session and leaves this
   one for reading, or deletes the marker, clears the context and submits the resume line. Record
   uncommitted work in the handoff; it stays in the tree.

Until the resume line is sent, the mod refuses `/resume` (and `/continue`), `/branch` and `/teleport`,
so its `/clear` can only end this session; `/sup-handoff-now cancel` stops a handoff that still waits
for its marker. Windows that remain: the rewind menu (`/rewind`, double Esc) can switch to the
pre-`/clear` conversation, and an owner's own `/clear` during the handoff turn can make the mod report
wrongly or clear the fresh context. The mod checks right before and right after its `/clear`; its
report names the handoff doc and, when another conversation was closed, its id for `/resume`.
