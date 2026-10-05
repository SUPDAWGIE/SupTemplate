# Run dashboard

A live, glanceable view of a long run — a `/sup-autopilot` flight or any phase-gated program — as one
static HTML page that needs no build step, no dependencies and no network.

Harvested from the `nick-vels/skills` Autopilot (MIT); the mechanism and the reasoning behind it are
theirs, the page and the state schema are this template's own.

**Every run owns an ID and its own state file.** That is the whole architecture: with one shared
`state.js`, a second parallel run silently becomes the first one's dashboard. With per-run state,
nothing a second run does can touch the first one's telemetry.

Python 3.10+, standard library only. Install it as `tools/run_dashboard/` (the documented location;
`run_state.py` finds the repo root by walking up to the first `.git` or `CLAUDE.md`, so another
location works too, as long as the folder holds `run_state.py`, `dashboard.html` and `index.html`
together). Enable guide: [../run-dashboard.md](../run-dashboard.md).

## The files

| File | Role |
|---|---|
| `production/run-dashboard/runs/<run-id>/state.js` | **the truth for one run, and the only thing anything writes.** One `window.STATE =` line, then plain JSON |
| `production/run-dashboard/registry.js` | `window.REGISTRY =` — the index over every run: id, slug, title, status, clocks, state path |
| `production/run-dashboard/dashboard.html` | one run's view, addressed as `dashboard.html?run=<id>` — copied from the template here on `init`/`serve` and **never edited after** |
| `production/run-dashboard/index.html` | the run list: active runs first, then the recent finished ones |

They live under `production/` because the run's telemetry is not durable knowledge: the record that
travels with the repo is the design, its manifest and the commits. `production/` is gitignored, so a
stale dashboard never lands in a diff.

The page re-reads its own `runs/<id>/state.js` every ten seconds **by appending a cache-busted
`<script src>`**, not by reloading itself: in-app panes (Claude Desktop, IDE viewers) silence
`location.reload()` and `<meta http-equiv="refresh">` but do not touch sub-resource loading. Scroll
position and selection survive, and a real browser behaves identically. Writes are atomic (`.tmp` then
replace, retried on `PermissionError` because Windows has no `FILE_SHARE_DELETE`, so the poll loop itself
can break a rename), so a poll that lands mid-write keeps the last good state instead of showing
half a file.

**The page checks identity, not just freshness.** If the state it polled carries a different `runId`
than the one in the URL it renders a blocking error rather than the other run's numbers — showing the
wrong run's telemetry is worse than showing none. A state that vanishes blocks only after three
consecutive failed polls, so a mid-write blink is not an alarm.

## Use

```bash
python tools/run_dashboard/run_state.py init --slug perk-shop-sort --title "..." --size M --crew standard
#   RUN_ID=perk-shop-sort--20260820T114233--9f0c
python tools/run_dashboard/run_state.py serve          # one server for every run; prints the URL
```

`init` mints the ID (`<slug>--<UTC timestamp>--<4 hex>`) and prints it as `RUN_ID=<id>`. **Capture it
and pass `--run <id>` on every later call**, or `export RUN_DASHBOARD_ID=<id>` once for the shell.
There is no `--force` any more and no run to overwrite: a fresh `init` is always a fresh directory.

Then open the printed URL in a browser or an in-app browser pane. **A `file://` path handed to an
in-app pane shows nothing**: the pane inlines the HTML into a `data:` URL, the origin
becomes `null`, and `state.js` never loads. Serving over http is what makes it work; a real browser
can still open the file directly.

Move the run as it happens — each call is one edit and roughly thirty tokens:

```bash
run_state.py stage implement --status active --note "3 of 5 done" --run $RUN
run_state.py task 04 --title "Filter panel" --wave 3 --zone "src/ui/filters/" --status in-progress --run $RUN
run_state.py task 04 --status done --tests 431/0 --commit d4e5f6a --run $RUN
run_state.py set requirements.done 11 --run $RUN
run_state.py finish --run $RUN                         # closes stages and stops this run's clocks
```

`--bump-repairs` / `--bump-handoffs` / `--bump-retries` increment the per-task counters.

### Which run a write belongs to

`--run` > `RUN_DASHBOARD_ID` > the single unfinished run updated in the last 24 h > **refusal**.
The last step is the point: an ambiguous write is refused with the candidate IDs listed (abandoned
ones marked `stale?`), never guessed. `--run` also takes a bare slug when exactly one unfinished run
carries it; two and it refuses the same way. A finished run is a record — writing to it is refused,
and a second `finish` is a no-op.

### The server

One server for the whole checkout, on **63100** by default (`--port` overrides), serving
`production/run-dashboard/`. `serve` writes `whoami.json` naming this repo root; the reuse probe fetches
it before adopting anything, so another checkout's dashboard sitting on 63100 is never mistaken for
ours — that case falls back to an ephemeral port with a one-line notice. A `serve.pid` whose process is
gone, or whose server answers with someone else's `whoami`, is deleted and replaced.

**`finish` never stops the server** — finished runs stay reviewable and other runs may still be
writing. Only `stop` stops it, and that is an explicit decision.

```bash
run_state.py list                        # every registered run, newest first, with status
run_state.py prune --keep 20             # delete the oldest FINISHED run dirs beyond 20
run_state.py prune --close-stale 24      # mark abandoned runs finished so routing stops seeing them
run_state.py stop                        # the only thing that stops the shared server
```

`init` auto-prunes to 20 finished runs, so the tree stays bounded without anyone remembering to.

### Legacy singleton — temporary

An untouched tree that still has a root `state.js` and **zero** registered runs keeps working: writes
go to the singleton with a warning, and a bare `dashboard.html` renders it. Once any run is registered,
writers never fall back and `dashboard.html` with no `?run=` redirects to the index. This path is a
compatibility shim for callers that predate run IDs, not a supported mode.

## What it shows, and why each earns its place

- **Progress** — the road travelled, weighted by how long stages actually take, with the implement
  stage moving on its share of finished tasks. It advances with every task instead of standing still
  for hours and jumping at the end.
- **Task coverage** — the completion number that matters: how many of the owner's own requirements
  are closed, counted against LIVE ones only (dropped and deferred rows leave the denominator, or an
  honest run looks unfinished for ever). Progress measures effort; coverage measures value, and when
  they diverge this one is right.
- **Stages** — the whole road from the first minute, including what was skipped and why. A stage
  silently left pending reads as a stuck run.
- **Progress of work** — tasks grouped by wave, labelled where a wave is genuinely parallel, each with its
  zone and its own clock. `review` and `repair` are running states and carry clocks too: a task that
  "finished" in four minutes and then sat in review for twenty did not take four.
- **Blind acceptance** — empty until ship, then the blind checker's disagreements with our own ledger,
  drift marked in red.
- **Debt** — placeholders, decisions made for the owner, and what is owner-deferred. This is what
  separates "works" from "works for you", and 100% of tasks with two placeholders is not finished.

## Rules

- **Never edit `dashboard.html` or `index.html` in `production/`** — edit the templates in the tool
  folder and re-run `init` or `serve`, which copy them.
- **Keep the run ID.** A session that loses it is one refusal away from a stall, and one `--run`-less
  call away from writing someone else's run when it happens to be the only live one.
- **`startedAt` goes in when a thing starts, not when it ends.** Filling both in afterwards means the
  owner watched a frozen clock while the work was happening, and a column of times all ending in `:00`
  is the visible tell that they were written from memory.
- **A task's `startedAt` is its own launch time**, never the run's.
- **`finish --run <id>` at the end.** It stops that run's clocks and its polling; a run whose dashboard
  still says "running" a day later is lying to the person who trusted it.
- **A finished run is a RECORD, and repairs cannot reopen it.** Writes to a finished run are refused
  by design, so a post-review repair has exactly two honest homes: `finish` LATER (after the repairs
  land), or let the repairs live OUTSIDE the run and say so in the report. Re-opening the record to
  make the numbers look tidier is the thing this refusal exists to prevent.

## Tests

```bash
python -m unittest discover -s tools/run_dashboard/tests -p "test_*.py"
```

Stdlib only, no network, no browser. Every case repoints `run_state.BASE` at a temp dir. The pages'
decision logic is executed under `node` when it is on `PATH` (those two cases skip without it).
