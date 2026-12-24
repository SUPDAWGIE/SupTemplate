# sup-handoff

Hands a long session's work on, through the `/sup-handoff` skill and the task record: by default to a
**new session** that Claude starts, leaving the old one as it is for you to read, or, with
`/sup-handoff-target clear`, to a fresh context in the same window. The steps below describe the clear
target; [Two targets](#two-targets-a-new-session-or-a-cleared-context) says what the new-session target
does instead.

The mod needs one file beside the skill: copy [skill-section/claude-mod.md](skill-section/claude-mod.md)
to `.claude/skills/sup-handoff/references/claude-mod.md`. It tells the handoff turn what to do with the
marker; without it a handoff ends with "хід /sup-handoff завершився без маркера".

## What you see

1. When the context reaches 40 % (the `askAtPercent` option), a question: **"Контекст 41%. Передати
   роботу в чистий контекст?"** (with the session target, **"...в нову сесію?"**) with **Передати**
   and **Не зараз**. It comes between turns, never in
   the middle of one (a figure that arrives during a turn waits for the turn's end), and never while
   background work runs: a subagent, shell or monitor that the classic `Stop` hook still lists in
   `background_tasks`. The question then waits for the first turn end that lists none, so pressing
   **Передати** never leaves a job's result to a context that did not start it. `/sup-handoff-now` is not held back: you chose the moment. It appears only
   where a session is on screen (terminal or desktop), never in a headless run, never while a handoff
   is under way, and never twice at once. **Не зараз** (or closing the question) asks again 10 points
   higher.
2. **Передати** runs `/sup-handoff production/session-state/handoff/<session-id>.path` (with the
   session target, `<session-id>.session.path`). Claude writes
   the handoff into the task record (`docs/tasks/<task>/handoff-<date>.md`), with the uncommitted files
   and any subagents or background jobs still running, then writes the handoff's path into that marker
   file.
3. When that turn ends, the mod deletes the marker, runs `/clear`, and sends the fresh context, as your
   own words:

   ```
   Read docs/tasks/<task>/handoff-<date>.md and continue the work.
   ```
4. The fresh context is not asked again until a context figure below the threshold has been seen, so
   the old figures that arrive right after `/clear` stay quiet.

`/sup-handoff-now` does steps 2 and 3 at once, without the question. `/sup-handoff-now cancel` stops a handoff
that still waits for its marker.

### Two targets: a new session or a cleared context

`/sup-handoff-target [session | clear]` sets where the work goes:

| Target | After the handoff turn |
|---|---|
| `session` (default) | The handoff turn itself starts a new session in the same folder that continues the work; this session is left as it is, for reading. |
| `clear` | The mod clears this session's context and the work continues in it, as in steps 3 and 4 above. |

The target lives in `production/session-state/handoff/target.json` as `{ "target": "...", "at": <ms> }`,
beside the auto mode's file and per PC; only this mod writes it. A missing, unreadable or unknown
file reads as `session`. `/sup-handoff-target` alone shows the target in force.

The skill gets one argument, the marker path, so the target rides in the marker's name:
`<session-id>.session.path` for a new session, `<session-id>.path` for clear. With a `.session.path`
marker, the skill (its reference "When the sup-handoff mod runs you"; only in this mod-run branch,
never on a manual `/sup-handoff`), after writing the handoff:

1. reads its own desktop-app session (`mcp__ccd_session_mgmt__get_session` `"self"`) and writes the
   doc's **Session chain**: a numbered list, one row per session of the task, with the desktop-app
   session id, the Claude session id, the title and the date, the earlier rows copied from the
   previous handoff doc of the task;
2. stops if `production/session-state/handoff/<session-id>.cancel` exists (see below);
3. starts the new session with `mcp__ccd_session__start_session` (`initiation "user_asked"`: you
   answered **Передати**, typed `/sup-handoff-now` or turned on `/sup-handoff-auto`;
   `context "fresh"`, no worktree, title `<task title> · <N+1>`). Its first message makes it the owner
   of the run-dashboard run the doc names (`run_state.py adopt --run <run>`, so the automatic handoff's
   AutoPilot check finds the run in the new session), names the work still running in the old session,
   reads the doc, names the chain, and ends with your note when there is a non-blank one;
4. writes the marker last: line 1 the doc's path, line 2 `new-session: <local_… id>`, or
   `new-session: none (<reason>)` when the tool is missing (a plain terminal) or the app refused;
5. after a start, goes quiet: in that turn and on any later wake-up (the app wakes the old session
   when the new one ends a turn) it answers only **"Роботу продовжено в сесії <name>."**, resumes
   nothing and writes no files.

When that turn ends, the mod reads line 2:

- **A session id:** no `/clear`, no resume line. A dim line and toast say **"sup-handoff: роботу
  продовжено в новій сесії local_… . Документ передачі: <doc>. Ця сесія лишається як є, для
  читання; контекст не очищено."** The marker goes, the handoff is over, and this session is not
  asked again (its context only grows).
- **An explicit `none (...)`:** the clear flow of steps 3 and 4, with a line in the cleared context
  that says why (**"sup-handoff: нову сесію не запущено (<reason>), тому контекст очищено і робота
  продовжується тут..."**).
- **Anything else** (no second line, or a value that is not a desktop-app id: only `local_` followed
  by letters, digits and dashes counts, so `failed (...)` or `null` do not; an id followed by a note
  such as `local_ab12 (started)` still counts as the id): a new session may be running, so nothing is
  cleared and no resume line is sent. The report says **"sup-handoff: незрозуміло, чи запущено нову
  сесію (...). Контекст не очищено, продовження не надіслано. Перевірте список сесій у
  застосунку..."**, with the doc, and ends with what to do if there is no new session: write
  **«продовжуй»** in this session, which then resumes the work.

`/sup-handoff-now cancel` during a session handoff also writes
`production/session-state/handoff/<session-id>.cancel`. The handoff turn checks it before it starts
the session; finding it, it starts none and writes `new-session: none (cancelled)`. A cancel can
still come too late, after that last check, so the answer promises only **"якщо сесію ще не запущено, її не запустять"**. The mod never clears or
resumes for a cancelled handoff, but it still reads that turn's marker when the turn ends: a started
`local_…` session is reported honestly (**"sup-handoff: скасування запізнилося: нову сесію … вже
запущено, і робота продовжується там..."**) and the conversation stays quiet, not asked again;
`none (cancelled)` is reported as **"...робота лишається тут"**. Until that turn ends, no handoff is
offered and `/sup-handoff-now` waits. The next handoff removes a stale cancel file.

Your note (`/sup-handoff-now <note>`) reaches a new session through
`production/session-state/handoff/<session-id>.note.txt`, which the mod writes before the skill
runs (only for a non-blank note) and removes with the marker; the skill puts it last in the new session's first message. A note
sent before the handoff turn starts joins that file; one sent after it started is added too, with a
warning that it may come too late (the turn may have started the new session already). In the
fallback, and with the clear target, the note rides in the resume line as before. The automatic
handoff (below) works the same with either target; its countdown names it.

**Reading earlier sessions.** Every handoff doc of a task carries the whole chain. In the desktop app
a later session reads an earlier one with `mcp__ccd_session_mgmt__list_events` and its desktop-app
id; anywhere, its transcript is `~/.claude/projects/<project dir>/<Claude session id>.jsonl`. The old
session stays in the app's session list; nothing archives it.

Any other text after the command is your note for the fresh context:
`/sup-handoff-now /sup-code-review src/search.ts look at the sorting first`.
The resume line ends with `The owner's note, sent with /sup-handoff-now: <your text>`, after the read
step, so the fresh context reads the handoff first and then acts on the note, a slash command in it
included. A note sent while a handoff is already under way (after **Передати**, for example) joins
it; one that arrives after the resume line has gone out is reported back with its text, to send as an
ordinary message.

### Automatic handoff

`/sup-handoff-auto [off | autopilot | always]` sets whether the mod asks or hands off by itself:

| Mode | At the threshold |
|---|---|
| `off` (default) | Asks, as above. |
| `autopilot` | Hands off by itself while this session owns a live AutoPilot run; otherwise asks. |
| `always` | Hands off by itself. |

A live run is an entry of `production/run-dashboard/registry.js` (written by
`tools/run_dashboard/run_state.py`) with no `finishedAt`, not marked finished, whose `sessionId` is
this session's id. A missing or unreadable registry, or no such entry, means the mod asks.

"By itself" happens at the exact point the question would come, after every condition above holds
(threshold, between turns, no background work, a surface on screen, no handoff under way). A toast,
also kept in the transcript, says **"sup-handoff: контекст 45%. Передаю роботу в чистий контекст за
30 с. Скасувати: /sup-handoff-now cancel"**. After 30 seconds the mod checks again: a turn or
background work in flight holds the handoff exactly as it holds the question, and the countdown
starts over at the next safe turn end; a mode that no longer applies asks instead; otherwise it runs
the same `/sup-handoff` as **Передати**. During the countdown (or while it is held),
`/sup-handoff-now cancel` cancels it and counts as **Не зараз**: the threshold rises 10 points.
`/sup-handoff-now`, with or without a note, starts the handoff at once.

The mode lives in `production/session-state/handoff/auto-mode.json` as `{ "mode": "...", "at": <ms> }`:
per PC, since `production/` is gitignored. Only this mod writes it; a missing, unreadable or unknown
file reads as `off`. `/sup-handoff-auto` alone shows the mode in force and what it means. The
countdown is module state: a reload or restart drops it, and the next threshold check starts a new
one. `askAtPercent` 0 turns off the automatic handoff as well as the question.

### Waiting and failures

The `/sup-handoff` turn may queue behind a running turn for up to an hour; once it starts, it has 15
minutes to write the marker. A failure is written into the transcript as a dim line and shown as a
toast for 30 seconds, so it is still there when you come back. What stays as it was:

- Before `/clear`: the context is not cleared, and the report says so. The cases are: the turn ended
  without a marker; the marker is older than the handoff, empty, names a path outside the repository,
  or names a file that is missing or was not written during the handoff; the turn did not start within
  an hour or wrote no marker within 15 minutes; the skill request was refused; you ran
  `/sup-handoff-now cancel`; another session was open when `/clear` was due. The handoff doc, when one was written,
  stays, and the report names it. The marker stays too, unless the mod had already taken it.
- After `/clear`: the context is already cleared. If the resume line was refused or could not be sent,
  the report holds the whole line for you to send yourself.
- A failure before `/clear` arms the question again at once; after `/clear` the fresh context is armed
  by its first figure below the threshold.

### Your commands during a handoff

`/clear` clears whichever conversation is open when it runs, and the mod's `/clear` waits in the same
queue as the commands you type; once queued, nothing can take it back. So until the resume line is
sent, the mod refuses the commands that switch conversations, `/resume` (and `/continue`), `/branch`
and `/teleport`, with a line that names `/sup-handoff-now cancel`. A `/resume` you queue during the
handoff turn is answered that way before the mod's `/clear` runs, and the `/clear` ends the handed-off
session. In the desktop app a session has none of these commands (measured on 2.1.299: the headless
session lists only `/clear` among them).

Your own `/clear`:

- During the handoff turn, if the handoff is already written: the mod treats it as its own clear and
  sends the resume line into the cleared context.
- During the handoff turn, if the handoff is not written yet: the handoff ends. A report says your
  `/clear` ended it and gives the old session's id for `/resume`.
- Once the mod is clearing the context itself: the mod answers your `/clear`, since its own clear and
  the resume line follow at once.

The windows that remain:

- **The rewind menu.** `/rewind` (also `/checkpoint`, `/undo`) and a double Esc open the rewind
  selector, whose "resume previous session" row switches back to the conversation before the last
  `/clear`. Every fresh context this mod makes has that row. `/rewind` could be refused like
  `/resume`; a double Esc cannot. During a handoff, do not open the rewind menu.
- **Your own `/clear` during the handoff turn.** Where the project's SessionEnd hook runs before the mod
  hears about it, the mod can report wrongly ("not cleared") or clear your fresh context. During a
  handoff, let the mod do the `/clear`.
- `/sup-handoff-now cancel` is refused while the mod is clearing or sending the resume line.

The mod checks the open session right before queuing its `/clear`, and afterwards which session the
`/clear` ended. If a switch got in, no resume line is sent, and the report names the handoff doc and
both sessions, with the id for `/resume` when a conversation was closed.

### Other conversations

A pending handoff belongs to its conversation and is kept in the mod's store under that session id.
If a session switch the mod does not see opens another conversation, the handoff does not follow it
and does not block the question or `/sup-handoff-now` there. Come back within the wait and it carries on:
if the marker is written, the context is cleared and the resume line sent. Come back later and it is
cancelled, with a report. A desktop session that sleeps or restarts resumes the same way.

## Install

See [the mods README](../../README.md). For one terminal session without installing:
`claude --plugin-dir tools/claude-mods/plugins/sup-handoff`.

## Try it

These steps use the clear target: run `/sup-handoff-target clear` first. For the default, run
`/sup-handoff-target session` and expect a new session in the app's list instead of a cleared context.

1. Install it as above and open a new session on a test task.
2. Type `/sup-handoff-now`, or `/sup-handoff-now <a note>`. Claude runs `/sup-handoff`; when its turn ends
   the conversation clears and the resume line above, with the note last, arrives as the next prompt.
3. Check that `production/session-state/handoff/` holds no marker (`*.path`) and the task folder holds the
   handoff doc.
4. For the question, set `askAtPercent` to 5 (see the next section), send a prompt or two, and answer
   **Не зараз** once to see it come back 10 points higher.

## Change the threshold

The option is `askAtPercent`, a number from 0 to 100, default 40. In a terminal session `/config` lists
it as a row of the plugin. Or set it in your user settings, `~/.claude/settings.json` (plugin options
are not read from project settings):

```json
{
  "pluginConfigs": {
    "sup-handoff@project-mods": { "options": { "askAtPercent": 50 } }
  }
}
```

The new value applies when the mod next loads: in a new session, or at once after a change in
`/config`. A raised threshold after **Не зараз** lasts until the option changes or the context is
cleared.

## Turn it off

- One handoff: `/sup-handoff-now cancel` while it still waits for its marker, or during the
  automatic handoff's countdown.
- New sessions, keeping the handoff: `/sup-handoff-target clear`.
- The automatic handoff: `/sup-handoff-auto off`.
- Only the question: set `askAtPercent` to 0. `/sup-handoff-now` keeps working.
- The whole mod: `/plugin`, the Installed tab, then Disable; or put
  `"sup-handoff@project-mods": false` in `.claude/settings.local.json`.

## How it works

`hooks/register.ts` wires the engine events. `hooks/flow.ts` holds the decisions (threshold, re-ask,
re-arm, wait windows, marker verdicts, the stored record, resume text, failure reports, the
auto mode, its file and the live-run check, the handoff target, its file, the marker per target and
the `new-session:` line).
`tests/flow.test.ts` checks those decisions; `tests/hooks.test.ts` drives the whole flow through the
engine with an in-memory session, store and file system. `tests/test_skill_section.py` checks that the
skill's reference still says what the mod relies on, and in a project that it is installed. Every text
you see is in `hooks/flow.ts` and, for the command descriptions and a few replies, `hooks/register.ts`.

- The skill runs through `$.command.run` with the marker path as its only argument. One word, so the
  skill's `$1` is left alone and the engine appends the path as `ARGUMENTS:`; the skill's reference
  "When the sup-handoff mod runs you" says what to do with it. For the same reason the target rides in the
  marker's name and a new session's note in a file, never in a second argument.
- The mods API cannot create a session (`$.session` has `send`, `append` and `compact`, no create or
  fork), so the new session is started by Claude in the handoff turn, through the
  desktop app's `mcp__ccd_session__start_session`, and the marker's second line tells the mod whether
  it did. A plugin cannot type a line that starts with
  `/` (`$.prompt.submit` refuses it), so where `sup-handoff` is not a listed command the mod asks Claude
  in plain words to run the skill instead.
- A plugin's own `command.run` hooks do not see the calls it makes from a timer (measured with
  `claude plugin test` on 2.1.303), so the mod cannot stop its own queued `/clear` at the moment it runs.
  Instead it refuses the switching commands while a handoff is pending (its hooks do see yours), and
  checks the open session before and after its `/clear`.
- Reports come before the store write, and a failed store write is only logged to the debug log: the
  store keeps a handoff across a restart, and a live handoff goes on without it.
- Deleting the marker runs `python -I -c "import os, sys; os.remove(sys.argv[1])" <marker>`; without
  Python the marker is emptied instead.
- A prompt you queue while the handoff turn runs is answered in the old context before `/clear`.

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/sup-handoff
claude plugin test tools/claude-mods/plugins/sup-handoff
python -m unittest discover -s tools/claude-mods/plugins/sup-handoff/tests -p "test_*.py"
```
