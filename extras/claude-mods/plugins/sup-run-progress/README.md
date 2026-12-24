# sup-run-progress

While an autopilot run is live, a band above the prompt shows where it stands, and a pane shows
its stages and units. The data is the run dashboard's own (`production/run-dashboard/`, written by
`tools/run_dashboard/run_state.py`, the template's `run-dashboard` extra); the mod only reads it. That
extra has to be installed: without its files the band never appears.

## What you see

The band, in the terminal and in the desktop app's Code tab, one line while the run works:

```
Search redesign: plan B  Реалізація · 51% · задачі 2/11 · хвиля 1–2/3 · ⏱ 56 хв  [ Панель ] [ Дашборд ]
```

- the run's title, then `інша сесія` when this session did not start the run;
- the current stage, and progress computed exactly as the dashboard
  page computes it (stage weights, the implement stage moving on its share of finished units);
- units done of total (`задачі`), the current wave (the waves that have a unit running, else the
  first unfinished one, out of the last wave), and working time without the waits for you;
- on a narrow band the wave goes first, then the time, then the units; stage and progress stay;
- `не оновлювався N год`, in the warning colour, when the run is not finished and its `updatedAt`
  is more than 2 hours old: the dashboard page's stale badge, by the same rule;
- a run of another skill's flow (`run_state.py init --flow diagnose`, …) shows its own stage
  names, and its progress uses its own stage weights, both read from the state.

The band and the pane are in Ukrainian; the strings are in `hooks/model.ts` and `hooks/register.tsx`.
The dashboard page has its own language, and another flow's stage names come from the dashboard's
`flows.json` as they are written there.

A second line, violet, while the run waits for you (`run_state.py ask`):

```
⏸ чекає на тебе: план у чаті — чекаю на «так»
```

It shows the agent's note, or what that kind of wait asks when there is no note. While it waits,
the working time stands still, as on the page.

If a dashboard file stays unreadable for three polls in a row, a `⚠` line says so; until then the
band keeps the last good reading (a single failed read is a write landing mid-read).

**Панель** opens a pane: the run's state, stage, progress and working time; the waiting block with
how long it has waited; coverage of your requirements (`Покриття задачі`); every stage with its
status, time and note; the units grouped by wave with status, zone, time and repairs; and the blind
acceptance findings once the run has them (disagreements in red).

**Дашборд** first runs `python tools/run_dashboard/run_state.py serve`, which reuses a live
dashboard server or starts one that outlives the call, and opens
`http://localhost:<port>/dashboard.html?run=<id>` on the port it prints, in your default browser.
Nothing else starts the server after a reboot.
If `serve` fails, the port comes from `production/run-dashboard/serve.pid`, else `whoami.json`;
with neither, a short note says how to start the server. (The desktop
app draws a link to `http://localhost` as plain text, so the button asks Windows to open the
address, with `rundll32 url.dll,FileProtocolHandler`. On another system it cannot, and a toast shows
the address instead; to change that, edit `openDashboard` in `hooks/register.tsx`.)

## Which run

1. The unfinished run whose `sessionId` is this session's id. `run_state.py init` records it from
   `CLAUDE_CODE_SESSION_ID`. A `/clear` gives the session a new id; the run the old id started stays
   this session's.
2. Otherwise the newest unfinished run updated in the last 24 hours, marked `інша сесія`.
3. Otherwise nothing is drawn.

A run started before `run_state.py` recorded session ids carries none, so it always shows as
another session's.

The mod reads `registry.js` and the run's `state.js` every 5 seconds while a run is live and
every 60 seconds otherwise. It only reads files and never writes under `production/`; the only
processes it runs are the two behind **Дашборд**. A `state.js` whose `runId` is not the
run's is never shown under that run's name, the same identity check the page makes.

## Try it

From a terminal, for one session (it reloads when you save a file of the mod):

```bash
claude --plugin-dir tools/claude-mods/plugins/sup-run-progress
```

To install it, see [the mods README](../../README.md).

The band appears only while a run is live. To see it without a real run, ask that session to
start a throwaway one, so it carries the session's id, and to finish it afterwards:

```bash
python tools/run_dashboard/run_state.py init --slug band-trial --title "Спроба смуги"
python tools/run_dashboard/run_state.py stage implement --status active --run <RUN_ID>
python tools/run_dashboard/run_state.py task 01 --title "Перша задача" --wave 1 --status in-progress --run <RUN_ID>
python tools/run_dashboard/run_state.py ask plan --note "план у чаті" --run <RUN_ID>   # the violet line
python tools/run_dashboard/run_state.py answered --run <RUN_ID>
python tools/run_dashboard/run_state.py finish --run <RUN_ID>                           # the band goes
```

## Turn it off

- `/sup-run-progress` hides the band for this session and shows it again; `/sup-run-progress hide` and
  `/sup-run-progress show` say which.
- The whole mod: `/plugin`, the Installed tab, then Disable; or put
  `"sup-run-progress@project-mods": false` in `.claude/settings.local.json`.

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/sup-run-progress
claude plugin test tools/claude-mods/plugins/sup-run-progress
python tools/claude-mods/plugins/sup-run-progress/tests/make_fixtures.py
```

`hooks/model.ts` holds the parsing, the choice of run and the arithmetic, with no `$`;
`hooks/register.tsx` holds the hooks, the polling and the drawing; `types/index.d.ts` is the
`$.state` contract. The tests answer every file read from `tests/fixtures.ts`, which
`make_fixtures.py` writes by driving the real `run_state.py` in a temp folder and asking the real
`dashboard.html` (under node) for the numbers it computes and draws. It finds the dashboard in
`tools/run_dashboard/`; the variable `RUN_DASHBOARD_DIR` names another folder. After a change to either,
rerun the script and the tests: a test that then fails means the mod and the page disagree.
