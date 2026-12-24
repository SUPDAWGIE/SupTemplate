# Extra: Run dashboard (live view of a long run)

A glanceable, auto-refreshing page for a long run: `/sup-autopilot` flight, multi-wave
implementation, or any phase-gated program. It shows progress, stages, tasks grouped by wave, a journal,
whether the run waits for you, task
coverage, the blind-acceptance result and the debt (placeholders, assumed decisions, owner-deferred
items) while the work is still happening.

One small writer script (`run_state.py`), a `flows.json` of stage lists, two static HTML pages, no build step, no dependencies, no
network. Every run owns an ID and its own state file, so two parallel runs can never overwrite each
other's telemetry. Full mechanics: [run-dashboard/README.md](run-dashboard/README.md).

---

## Why you might want it

- A run takes more than a few minutes and the owner wants to see where it is without asking.
- Several agents or sessions work in parallel and each run needs its own honest status.
- You want the gap between "tasks done" and "requirements closed" visible, not buried in a report.

## Why you might NOT want it

- Short or single-task work. A task-local plan and the final report are enough.
- Nobody will look at the page. Every update is a tool call; unwatched telemetry is pure cost.

---

## Prerequisites

- **Python 3.10+, standard library only.** `run_state.py` imports `argparse`, `json`, `os`, `re`,
  `secrets`, `shutil`, `socket`, `subprocess`, `sys`, `time`, `urllib`, `datetime` and `pathlib`;
  nothing is pip-installed.
- A browser (or an in-app browser pane) that can open `http://localhost:<port>/`.
- `production/` gitignored (this template ships that). State lives in `production/run-dashboard/`.
- Optional: `node` on `PATH`, used by the tests that execute the pages' scripts.

---

## Enable

### 1. Copy the tool in

The tool derives the repo root by walking up from its own location to the first directory holding
`.git` or `CLAUDE.md` (falling back to two levels up), so `tools/run_dashboard/` and
`scripts/run_dashboard/` both work with no edits. Use whichever your project already uses for
tooling (see `.claude/rules/repo-layout.md`).

```bash
mkdir -p tools
cp -r extras/run-dashboard tools/run_dashboard
# optional: drop the tests if you do not want them in the project
# rm -rf tools/run_dashboard/tests
```

> **Note the rename:** the extras folder is `run-dashboard` (hyphen, so `enable-extra.sh` finds
> it); the installed folder is `run_dashboard` (underscore). The docs below use `tools/run_dashboard/`.

### 2. Make sure runtime state is ignored

State is telemetry, not durable knowledge, so it must not land in a diff:

```bash
grep -q '^production/' .gitignore || echo 'production/' >> .gitignore
```

Nothing is generated until the first `init`; it creates `production/run-dashboard/` itself.

### 3. Tell the agent when to use it

Add one line to the project's `CLAUDE.md` (or wherever your workflow section lives):

```markdown
Every AutoPilot run, and any other run the owner asks to track, starts the run dashboard
(`tools/run_dashboard/run_state.py`; guide: `extras/run-dashboard.md`). Keep the run ID and pass
`--run <id>` on every update. Run `ask <kind>` before ending a turn on a question to the owner.
```

`/sup-autopilot` and the design skills already do this once the extra is installed.

---

## How `/sup-autopilot` uses it

1. **init** once at the start of the run:

   ```bash
   python tools/run_dashboard/run_state.py init --slug <slug> --title "<what the run does>" --size M --crew standard
   #   RUN_ID=<slug>--20260820T114233--9f0c
   ```

   Other skills pick their own stage list with `--flow improve|diagnose|feature|review`
   (`flows.json`; see the tool README).

2. **Keep the `RUN_ID`** and pass `--run <id>` on **every** later call (or `export RUN_DASHBOARD_ID=<id>`
   once for the shell). Without it, a write is routed to the single unfinished run updated in the last
   24 hours and refused, with the candidate IDs listed, if that is ambiguous.
3. **Update as things happen**, one small call per edit:

   ```bash
   python tools/run_dashboard/run_state.py stage implement --status active --note "3 of 5 done" --run $RUN
   python tools/run_dashboard/run_state.py task 04 --title "Filter panel" --wave 3 --zone src/ui --status in-progress --run $RUN
   python tools/run_dashboard/run_state.py task 04 --status done --tests 431/0 --commit d4e5f6a --run $RUN
   python tools/run_dashboard/run_state.py set requirements.done 11 --run $RUN
   python tools/run_dashboard/run_state.py task 04 --did "..." --checked "..." --run $RUN
   python tools/run_dashboard/run_state.py log "what happened, in a sentence" --run $RUN
   python tools/run_dashboard/run_state.py ask plan --note "plan is in the chat" --run $RUN
   python tools/run_dashboard/run_state.py answered --run $RUN
   ```

   Record a task's start when it starts, not when it ends; a column of times that all end in `:00`
   means they were written from memory.
4. **serve** (one server for every run, default port 63100):

   ```bash
   python tools/run_dashboard/run_state.py serve
   ```

   It prints the URL. **Open that `http://` URL, not a `file://` path.** In-app browser panes inline a
   `file://` page into a `data:` URL, the origin becomes `null`, and the state file never loads.
5. **finish** when the run, including its repairs and required checks, is done:

   ```bash
   python tools/run_dashboard/run_state.py check --run $RUN
   python tools/run_dashboard/run_state.py finish --run $RUN
   ```

   A finished run is a record and refuses further writes. `finish` does not stop the server; only
   `run_state.py stop` does.

Housekeeping: `list` shows every registered run, `prune --keep 20` deletes the oldest finished runs,
`finish-stale --older-than 24` (or
`prune --close-stale 24`) closes abandoned ones. `init` auto-prunes to 20 finished runs.

---

## Verify it works

```bash
python tools/run_dashboard/run_state.py --help          # exit 0
python -m unittest discover -s tools/run_dashboard/tests -p "test_*.py"
```

The tests are stdlib `unittest` (pytest also runs them). They need no network and no browser: every
case repoints `run_state.BASE` at a temp dir, and the pages' decision logic runs under `node` when
`node` is on `PATH` (those cases skip otherwise). From a checkout of the template itself, point
`-s` at `extras/run-dashboard/tests`.

Then a live smoke test: `init` a throwaway run, `serve`, open the printed URL, and confirm the run
appears in the list and its dashboard updates after a `stage` call. `finish` it and `stop` the server.

---

## Disable / remove

```bash
python tools/run_dashboard/run_state.py stop     # if a server is still running
rm -rf tools/run_dashboard production/run-dashboard
```

Then drop the `CLAUDE.md` line from step 3. Nothing else in the template depends on it: no hooks, no
settings, no rules.
