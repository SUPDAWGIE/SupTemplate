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
location works too, as long as the folder holds `run_state.py`, `flows.json`, `dashboard.html` and `index.html`
together). Enable guide: [../run-dashboard.md](../run-dashboard.md).

## The files

| File | Role |
|---|---|
| `production/run-dashboard/runs/<run-id>/state.js` | **the truth for one run, and the only thing anything writes.** One `window.STATE =` line, then plain JSON |
| `production/run-dashboard/registry.js` | `window.REGISTRY =` — the index over every run: id, slug, title, status, clocks, `sessionId`, the open wait (if any), state path |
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
python tools/run_dashboard/run_state.py init --slug search-filters --title "..." --size M --crew standard
#   RUN_ID=search-filters--20260820T114233--9f0c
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

### Flows: a run for the everyday skills

AutoPilot's nine stages fit AutoPilot. The everyday skills get their own stage list, picked at `init`
with `--flow`:

| `--flow` | Skill | Stages (`id` · page name) |
|---|---|---|
| `autopilot` (default) | `/sup-autopilot` | Context, Interview, Design, Clarify, Contract, Task map, Implement, Review, Ship |
| `improve` | `/sup-improve` | `context` Research · `design` Design · `review` Review · `implement` Implement · `verify` Verify · `ship` Ship |
| `diagnose` | `/sup-diagnose` | `investigate` Investigate · `cause` Cause · `plan` Fix plan · `implement` Fix · `verify` Verify |
| `feature` | `/sup-design-feature` | `interview` Interview · `design` Design · `review` Review · `implement` Implement · `verify` Verify · `ship` Ship |
| `review` | a review of a recording, report or test data | `watch` Read through · `findings` Findings · `plan` Plan · `implement` Implement · `verify` Verify |

- The lists live in `flows.json` beside `run_state.py`; edit or add flows there. `init` copies the chosen
  list into the state with each stage's `label`, `help` and `weight`, so a run describes itself. The
  pages fall back to their own tables for a bare stage (every AutoPilot run).
- `stage` accepts only the run's own stage IDs and names them when it refuses.
- Give every new flow an `implement` stage: the page moves that ID on its share of done tasks.
- Owner approval is an `ask plan` wait, not a stage. A skill that stops at the plan runs `finish` there,
  and the stages it never reached read `skipped`.

A session already in progress attaches late by recording the steps already taken:

```bash
run_state.py init --slug login-timeout --title "Login: session timeout" --flow improve
run_state.py stage context --status done --did "Read the auth code and notes." --run $RUN
run_state.py stage design --status done --did "Wrote the plan." --run $RUN
run_state.py stage review --status active --what "Checking the plan." --run $RUN
```

### Details and the journal

`stage` and `task` take three short plain-language parts, each one or two sentences, which the page
opens on a tap:

```bash
run_state.py task P1A --what "Checking which form fields are still used." --run $RUN
run_state.py task P1A --status done --did "Removed two dead fields." --checked "12 of 12 tests passed." --run $RUN
run_state.py log "Found an old validation bug; fixing it separately." --ref P1A --run $RUN
```

- `--what` when the task or stage starts, `--did` and `--checked` when it ends. An empty value
  (`--did ""`) removes that part. They land in the item's `about` object.
- Every run keeps a `journal`. The writer records each stage and task status CHANGE, each `ask`, each
  `answered` that closed a wait, and the `finish`; stages that are auto-skipped are not recorded. `log`
  adds the agent's own note, optionally about a task or stage (`--ref`). The newest 300 entries are kept
  (`JOURNAL_MAX`).
- Write `log` for what the status changes do not say: a decision, a surprise, a repair and its cause,
  a handoff.

### Stages the run moved past are `skipped`

- `stage <id> --status active|done` marks every EARLIER stage still `pending` as `skipped`. Later stages
  are untouched, and so is an earlier stage already `done`, `failed` or `skipped`.
- `finish` marks every stage still `pending` as `skipped` and the `active` one `done`. An auto-skipped
  stage carries no clocks; it never ran.

A stage skipped by hand (`stage clarify --status skipped --note "..."`) still says why.

### Checking a run, and closing abandoned ones

```bash
run_state.py check --run $RUN        # what a reader of the page would find wrong
run_state.py check --all             # every registered run
run_state.py finish-stale --older-than 24 --dry-run   # list open runs silent for 24 h
run_state.py finish-stale --older-than 24             # close them
```

`check` is read-only. It prints one line per finding and exits 1; a clean run exits 0 (the summary goes
to stderr). It finds a `pending` stage before a later `done` or `active` one, a finished run with a stage
still open or a task not `done`, an open run silent for 2 h or more, and a wait for the owner older than
24 h (a forgotten `answered`). Run `check` before `finish` and fix what it lists.

`finish-stale` closes through `finish`'s own path and records `closedAs: "stale"`. The last update is the
later of the registry's and the state's `updatedAt`. `prune --close-stale` uses the same path.

`init` records `sessionId` from `CLAUDE_CODE_SESSION_ID` (`null` outside Claude Code), so tooling can find
the run its own session started. A session that continues another session's run takes it over with
`run_state.py adopt --run $RUN`, which updates the state and the registry under one lock. `set sessionId`
is not the same: it writes only the state.

### Waiting for the owner

```bash
run_state.py ask plan --note "plan is in the chat, waiting for a yes" --run $RUN
run_state.py answered --run $RUN
```

`ask <kind>` (`briefing`, `plan`, `action`, `stop`, `other`) sets `waiting = {kind, note, since}`.
`answered` closes it and appends the interval to `waits`. Any later `stage` or `task` event and `finish`
close an open wait too, so a forgotten `answered` cannot stop the clock for ever. Asking the same kind
again keeps the first `since`. Every working clock on the page (run, stage, task) leaves the waits out.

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

The page is written to be read tired and on a phone: plain short sentences, and it explains its own terms.

- **"What is happening now"** — a few sentences built from the state: the current stage, tasks done,
  a failure, what the run waits for, a silent run. A fact the state does not carry is left out.
- **The header state** — `running`, `Finished` or `waiting for you`, with a box naming what it waits for,
  the agent's note and how long the wait has lasted. A `not updated for N h` badge marks an open run
  silent for more than 2 h.
- **The tab title** — the run's own name first, so several open runs tell apart: `Name · 51%`,
  `● Name — waiting for you`, `✓ Name`.
- **Progress** — the road travelled, weighted by how long stages actually take, with the implement
  stage moving on its share of finished tasks. A finished run reads 100 %.
- **Task coverage** — the completion number that matters: how many of the owner's own requirements
  are closed, counted against LIVE ones only (dropped and deferred rows leave the denominator).
  Progress measures effort; coverage measures value, and when they diverge this one is right.
- **A "?" on every top card** and **"what is this?" under every stage** explain them on a tap.
- **Stages** — the whole road, including what was skipped and why.
- **Tasks** — grouped by wave, each with its zone, clock, tests, commit and repair counts in words, and
  "details" holding the three `--what/--did/--checked` parts.
- **Journal** — every entry as one plain sentence, newest first; the agent's own notes are bold.
- **Blind acceptance** — empty until ship, then the blind checker's disagreements with our own ledger,
  drift marked in red.
- **Debt** — placeholders, decisions made for the owner, and what waits for them.
- **The run list** opens with one line: how many runs go, wait for you, or went silent.

## Rules

- **Never edit `dashboard.html` or `index.html` in `production/`** — edit the templates in the tool
  folder and re-run `init` or `serve`, which copy them.
- **Keep the run ID.** A session that loses it is one refusal away from a stall, and one `--run`-less
  call away from writing someone else's run when it happens to be the only live one.
- **`startedAt` goes in when a thing starts, not when it ends.** Filling both in afterwards means the
  owner watched a frozen clock while the work was happening, and a column of times all ending in `:00`
  is the visible tell that they were written from memory.
- **A task's `startedAt` is its own launch time**, never the run's.
- **`ask` before the turn ends on a question to the owner, `answered` when the reply arrives.** Without
  the first, the owner's thinking time is billed as work.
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
decision logic is executed under `node` when it is on `PATH` (those cases skip without it).
