# sup-gauge

A compact gauge pinned under the prompt: how full the context is, how much of the 5-hour and weekly
limits is used, and how many minutes the prompt cache has left. It never doubles your own `statusLine`
in a terminal.

## What you see

One line, for example:

```
Контекст 63% 🔴 · 5 год 72% 🟡 · 7 дн 12% · кеш 41 хв
```

In a terminal Claude Code puts `⚠ sup-gauge:` in front of it (documented: a status line starts with `⚠`
and the mod's name). How the desktop app frames it is not documented; check it in the trial below.

| Segment | Where the figure comes from | 🟡 from | 🔴 from |
|---|---|---|---|
| `Контекст N%` | `$.session.usage()`, `context.percent` | 40 % | 60 % |
| `5 год N%` | `rateLimits`, kind `five_hour` | 70 % | 90 % |
| `7 дн N%` | `rateLimits`, kind `seven_day` | 70 % | 90 % |
| `кеш N хв` or `кеш холодний` | inferred, see below | no marker | no marker |

- **Used, not left.** `Контекст 63%` is the share of the window that is used. A status line of
  your own may print the share that is left: its `ctx 37%` would be this gauge's `Контекст 63%`.
- **Colour is a circle, not coloured text.** The status line takes plain text (the CLI's own schema for
  it says to draw the text "never as markup"), so a figure cannot be tinted. A yellow circle after the
  figure marks a warning, a red one marks red. 40 % is the context level where the handoff mod asks to
  hand off (`sup-handoff`, option `askAtPercent`). The level is decided on the rounded number the line
  shows, so 59.5 % reads `60%` and is red: number and marker always agree.
- **A segment with no figure is left out**, never shown as 0. A fresh session or one just cleared has no
  context figure until the first answer; off a subscription there are no limit figures. With nothing at
  all to show, there is no line.
- **The cache countdown is inferred, not measured.** The mod does not read the cache. It counts down from
  the end of the main conversation's last turn. Claude Code's documentation (prompt caching page) gives the main conversation a one-hour cache on a subscription within plan usage and five
  minutes with an API key, a cloud provider or usage credits; each request that hits the cache resets
  the timer. So:
  - `кеш 60 хв` right after a turn, counting down once a minute; `кеш холодний` at the lifetime and after;
  - it is hidden while a turn runs (that turn's own requests keep the cache warm), and it ignores
    subagents' turns;
  - a turn that ended on an API error with no response (for example an expired sign-in) does not restart
    it;
  - the end time is kept per session in the plugin store, so a restart, a wake-up of the app's sleeping
    session or a `/resume` goes on from it; a session with no known turn shows no countdown;
  - the option `cacheMinutes` (1 to 60, default 60) sets the lifetime: use 5 on an API key, or when your
    plan usage has run out and credits are being used. The mod does not detect that by itself.

### Where it is drawn

- **The desktop app, always.** The settings are not even read for it.
- **A terminal, only when the settings hold no `statusLine`** (any settings file: user, project, local
  or managed), so your own line is never doubled. A terminal that shares the session with the app keeps
  that rule. If the settings cannot be read, a terminal stays quiet.
- **Not on the phone, not in VS Code, not in a headless run.** A WSL session in the app runs no mods
  at all (documented: plugins are not available there).
- The rule is read again every 30 s, so adding or removing a `statusLine` takes effect without a restart.

### `/sup-gauge`

| You type | What happens |
|---|---|
| `/sup-gauge` | Says whether the gauge is on, what the line reads, or why it is not drawn here (a `statusLine` in the settings, a session shown nowhere, no figures yet, or the last failed read). |
| `/sup-gauge off` | Switches it off for this machine: every session on it, now and after a restart. Stored in `$.store`. |
| `/sup-gauge on` | Switches it back on and says what the line reads. |

`/sup-gauge off` and `on` take effect in other open sessions within 30 s. A switch that cannot be saved is
reported and not applied. `/sup-gauge увімкнути` and `/sup-gauge вимкнути` work too.

### What it reads and writes

It reads `$.session.usage()`, `$.session.surfaces()`, `$.settings.read()` (terminal only) and its own
store keys. It writes the pinned line (`$.ui.status`) and two kinds of store keys: `enabled` and
`turn:<session id>` (a time in ms, dropped after a week). It makes no network call, starts no process,
reads or writes no file, sends no prompt and shows no toast; `claude plugin validate` lists exactly
these `$` calls. It never reads message text.

## Try it

1. Load it: see [the mods README](../../README.md). For one terminal session without installing:
   `claude --plugin-dir tools/claude-mods/plugins/sup-gauge`.
2. In the desktop app, send any message. When the turn ends, a line should appear under the prompt with
   the context and limit figures and `кеш 60 хв`. **This is the first thing to check:** that the
   app draws the line was read from the CLI's code (version 2.1.303), not seen. If no line appears, run `/sup-gauge`: it says whether the gauge thinks it is drawing.
3. Check whether the app also draws your own `statusLine`. If it does, both lines show the context and the
   limits; `/sup-gauge off` keeps just yours.
4. Let a minute pass: `кеш 60 хв` becomes `кеш 59 хв`. Come back after the cache lifetime: `кеш холодний`.
5. The markers appear when a figure reaches its level (context 40 % and 60 %). `/sup-gauge` shows the
   current line in words.
6. Terminal path: with your user `statusLine`, `/sup-gauge` should say it is not drawn there. To see the
   terminal drawing without editing any settings, load only the project and local settings:
   `claude --plugin-dir tools/claude-mods/plugins/sup-gauge --setting-sources project,local`.

## Turn it off

- The gauge only: `/sup-gauge off` (this machine); `/sup-gauge on` brings it back.
- The whole mod: `/plugin`, the Installed tab, then Disable; or put
  `"sup-gauge@project-mods": false` in `.claude/settings.local.json`.

## How it works

`hooks/model.ts` holds the rules with no `$`: thresholds and rounding, reading the usage figures, the
words of the line, the countdown, the terminal rule, the `/sup-gauge` arguments and answers, the stored
values. `hooks/register.ts` holds the hooks. There is no `types/index.d.ts`: nothing is kept in `$.state`.

- **One line, one queue.** Every change and every draw runs through one promise queue, so a turn's end,
  a timer tick and a `/sup-gauge` never interleave. A draw reads the switch, the surfaces, the settings (only
  when a terminal is among the surfaces) and the usage, builds the line, and pushes it only when the
  text changed. The first draw of a load always pushes, even a clear, so a line left by an earlier load
  of the mod does not stay.
- **When it draws:** at `session.start`; on `session.measure` (after each turn and when a limit moves);
  when a main-loop turn starts or ends; when a client attaches or leaves (`session.attach`,
  `session.detach`: the app connects after a headless session has started); after `/clear`, `/resume`
  and `/branch` (`classic.SessionStart`, which does not run in a plugin you install where an organization
  manages Claude Code; the timer covers it there); and every 30 s from a `$.clock.every` timer.
- **Turns.** The main loop's turn id says which turn is running, not a flag, so a turn queued right
  behind another does not lose the hidden countdown. A subagent's turn is ignored.
- **A failed read** (usage, settings, store, session id) leaves that figure out and is remembered for
  `/sup-gauge` and written once to the debug log; it is never a toast, and a draw never throws.
- **Why `$.ui.status`.** It is the one-line status slot: one per mod, kept until replaced. In the CLI's
  code (version 2.1.303, read, not run in the app) a headless session keeps the latest line of each mod
  and replays it when a client attaches. The band above the prompt is already used by other mods of
  this marketplace (`sup-decide`, `sup-run-progress`).
- **The words** are Ukrainian and all in `hooks/model.ts` (one failure line is in `hooks/register.ts`).

## Develop

```bash
claude plugin validate --strict tools/claude-mods/plugins/sup-gauge
claude plugin test tools/claude-mods/plugins/sup-gauge
```

`tests/model.test.ts` checks the rules with no engine: the thresholds at each boundary and on the rounded
figure, reading the usage figures (missing, duplicate, other and malformed readings), the exact words of
the line, the countdown, which turns warm the cache, the terminal rule for every surface mix, the `/sup-gauge`
arguments and answers, and the stored values. `tests/gauge.test.ts` drives the module through the engine
on a mocked clock and an in-memory store: where it draws, what the line says after a measure, a turn and
a tick, the countdown, a restart and `/clear`, `/sup-gauge on` and `off`, every failing read, a second
`session.start`, and that no network, file, process, prompt or toast call is ever made.
