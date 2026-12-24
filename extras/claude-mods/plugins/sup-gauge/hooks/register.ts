// sup-gauge: a compact gauge pinned under the prompt with $.ui.status: the context percent, the
// five-hour and weekly limits, and the minutes until the prompt cache goes cold, e.g.
//   Контекст 63% 🔴 · 5 год 72% 🟡 · 7 дн 12% · кеш 41 хв
// The desktop app always gets it. A terminal gets it only when the settings hold no `statusLine` of
// the owner's own, so that line is never doubled. /sup-gauge on|off switches it for the machine.
//
// What runs, and when (one queue: a state change and a draw never interleave):
// - a draw reads the switch from $.store, the surfaces, the settings (only when a terminal is among
//   the surfaces) and $.session.usage(), builds the line and pins it with $.ui.status, only when the
//   text changed;
// - a draw happens at session.start, on session.measure, when a main-loop turn starts or ends, when a
//   client attaches or leaves, after /clear, /resume and /branch, after /sup-gauge, and every 30 s;
// - the cache countdown starts at the end of a main-loop turn and is hidden while one runs (its own
//   requests keep the cache warm); the end time is kept in $.store per session, so a restart goes on.
// Nothing here uses the network, a file, a process or a prompt; the only things written are the
// switch and the turn marks in $.store. The engine follows `$` through the module, so every function
// that takes it is declared at the top level.
import type { EngineInterface, Register, Timer } from 'claude-code'

import {
  COMMAND_DESCRIPTION,
  COMMAND_HINT,
  DEFAULT_CACHE_MINUTES,
  REFRESH_MS,
  STORE_ENABLED,
  TURN_KEY_PREFIX,
  configuredCacheMinutes,
  figuresOf,
  gaugeText,
  hasStatusLine,
  isStaleMark,
  minutesToCold,
  parseCommand,
  placementFor,
  readTurnMark,
  replyText,
  saveFailedText,
  shortError,
  turnKey,
  warmedCache,
} from './model'
import type { Command, Outcome } from './model'

type Engine = EngineInterface
type Read<T> = { ok: true; value: T } | { ok: false }

const FAILED_TEXT = 'Не вдалося виконати /sup-gauge; спробуй ще раз.'

// Module variables start over on a reload or in a new process; $.store keeps what must survive.
let cacheMinutes = DEFAULT_CACHE_MINUTES
/** The last good read of the switch. */
let isEnabled = true
/** What this module pinned last: undefined is a clear, null means it has pinned nothing yet. */
let pinned: string | undefined | null = null
let lastOutcome: Outcome = { kind: 'no-data' }
/** The last failed read of the latest draw, for /sup-gauge. */
let lastError: string | undefined
let lastLogged: string | undefined
/** When the main loop's last turn ended, for the session it names; at is undefined if none is known. */
let mark: { sid: string; at: number | undefined } | null = null
/** The id of the main-loop turn that is running, if any. */
let runningTurn: string | null = null
let ticker: Timer | null = null
let queue: Promise<unknown> = Promise.resolve()

// ── the queue ───────────────────────────────────────────────────────────────

/** One change at a time. Hooks never await this queue, except /sup-gauge, which answers from its result. */
function serial<T>(work: () => Promise<T>): Promise<T> {
  const result = queue.then(work)
  queue = result.catch(() => undefined)
  return result
}

function fire(work: () => Promise<unknown>): void {
  void serial(work).catch(() => undefined)
}

// ── reading ─────────────────────────────────────────────────────────────────

/** A failure is remembered for /sup-gauge and written once to the debug log, never shown as a toast. */
function note($: Engine, error: string): void {
  lastError = error
  if (error === lastLogged) return
  lastLogged = error
  $.ui.log(`sup-gauge: ${error}`, { to: 'debug' })
}

/** One read of the engine; a failure is noted and leaves the figure out of the line. */
async function read<T>($: Engine, label: string, work: () => Promise<T>): Promise<Read<T>> {
  try {
    return { ok: true, value: await work() }
  } catch (err) {
    note($, `${label}: ${shortError(err)}`)
    return { ok: false }
  }
}

/** The end of the last turn of the open session: from memory, else from the mark $.store kept. */
async function turnEndedAt($: Engine): Promise<number | undefined> {
  const id = await read($, 'session', () => $.session.id())
  if (!id.ok) return mark?.at
  if (mark === null || mark.sid !== id.value) {
    const stored = await read($, 'store', () => $.store.get(turnKey(id.value)))
    if (!stored.ok) return undefined
    mark = { sid: id.value, at: readTurnMark(stored.value) }
  }
  return mark.at
}

/** Minutes until the cache goes cold; undefined while a turn runs or before the first one ended. */
async function cacheLeft($: Engine): Promise<number | undefined> {
  if (runningTurn !== null) return undefined
  const at = await turnEndedAt($)
  if (at === undefined) return undefined
  return minutesToCold(at, await $.clock.now(), cacheMinutes)
}

// ── drawing ─────────────────────────────────────────────────────────────────

/** Pins the line, or clears it with undefined; a text that is already pinned is not pushed again. */
function pin($: Engine, text: string | undefined): void {
  if (pinned === text) return
  pinned = text
  $.ui.status(text)
}

async function decide($: Engine): Promise<{ text: string | undefined; outcome: Outcome }> {
  const flag = await read($, 'store', () => $.store.get(STORE_ENABLED))
  if (flag.ok) isEnabled = flag.value !== false
  if (!isEnabled) return { text: undefined, outcome: { kind: 'off' } }

  const surfaces = await read($, 'surfaces', () => $.session.surfaces())
  const seen = surfaces.ok ? surfaces.value : []
  // An unreadable settings file counts as a status line: better no gauge than a doubled line.
  let hasLine = false
  let isSettingsUnknown = false
  if (seen.includes('terminal')) {
    const settings = await read($, 'settings', () => $.settings.read())
    hasLine = settings.ok ? hasStatusLine(settings.value) : true
    isSettingsUnknown = !settings.ok
  }
  const placement = placementFor(seen, hasLine)
  if (placement === 'no-surface') return { text: undefined, outcome: { kind: 'no-surface' } }
  if (placement === 'statusline') {
    return { text: undefined, outcome: { kind: isSettingsUnknown ? 'no-settings' : 'statusline' } }
  }

  const usage = await read($, 'usage', () => $.session.usage())
  const text = gaugeText(usage.ok ? figuresOf(usage.value) : {}, await cacheLeft($))
  return text === undefined ? { text, outcome: { kind: 'no-data' } } : { text, outcome: { kind: 'shown', text } }
}

/** One draw: decides, pins, and says what it came to. Never throws. */
async function draw($: Engine): Promise<Outcome> {
  lastError = undefined
  let text: string | undefined
  let outcome: Outcome
  try {
    ;({ text, outcome } = await decide($))
  } catch (err) {
    // A fault of the gauge itself: no line is better than a wrong one.
    note($, shortError(err))
    text = undefined
    outcome = { kind: 'no-data' }
  }
  // A clean draw forgets the last logged failure, so one that comes back is logged again.
  if (lastError === undefined) lastLogged = undefined
  pin($, text)
  lastOutcome = outcome
  return outcome
}

// ── turns and marks ─────────────────────────────────────────────────────────

/** Records the end of a main-loop turn for the open session, in memory and in $.store. */
async function noteTurn($: Engine): Promise<void> {
  const id = await read($, 'session', () => $.session.id())
  if (!id.ok) return
  const now = await $.clock.now()
  mark = { sid: id.value, at: now }
  await read($, 'store', () => $.store.set(turnKey(id.value), now))
}

/**
 * The end of a main-loop turn: note it if it warmed the cache, let the next turn's start stand if it
 * came first, draw.
 */
async function endTurn($: Engine, turnId: string, isWarm: boolean): Promise<void> {
  try {
    if (isWarm) await noteTurn($)
  } catch (err) {
    note($, `turn: ${shortError(err)}`)
  }
  if (runningTurn === turnId) runningTurn = null
  await draw($)
}

/** Drops the marks of other sessions that are unreadable or a week old. */
async function prune($: Engine): Promise<void> {
  try {
    const now = await $.clock.now()
    const own = turnKey(await $.session.id())
    for (const key of await $.store.keys()) {
      if (!key.startsWith(TURN_KEY_PREFIX) || key === own) continue
      if (isStaleMark(await $.store.get(key), now)) await $.store.delete(key)
    }
  } catch (err) {
    $.ui.log(`sup-gauge: pruning old turn marks failed (${shortError(err)})`, { to: 'debug' })
  }
}

// ── /sup-gauge ──────────────────────────────────────────────────────────────

/** On and off write the switch first; a switch that cannot be saved is not applied. */
async function answer($: Engine, command: Command): Promise<string> {
  if (command.kind === 'on' || command.kind === 'off') {
    try {
      await $.store.set(STORE_ENABLED, command.kind === 'on')
    } catch (err) {
      return saveFailedText(shortError(err), isEnabled)
    }
    isEnabled = command.kind === 'on'
  }
  const outcome = await draw($)
  return replyText(command, outcome, lastError)
}

// ── hooks ───────────────────────────────────────────────────────────────────

export const register: Register = (on, options) => {
  cacheMinutes = configuredCacheMinutes(options.cacheMinutes)

  on('session.start', async ($, e, next) => {
    try {
      await $.command.register({
        name: 'sup-gauge',
        description: COMMAND_DESCRIPTION,
        argumentHint: COMMAND_HINT,
        immediate: true,
      })
    } catch (err) {
      // the gauge works without its command
      $.ui.log(`sup-gauge: /sup-gauge was not registered (${shortError(err)})`, { to: 'debug' })
    }
    ticker?.cancel()
    ticker = $.clock.every(REFRESH_MS, () => fire(() => draw($)))
    fire(() => prune($))
    fire(() => draw($))
    return next(e)
  })

  on('command.run', { command: 'sup-gauge' }, async ($, e) => {
    const command = parseCommand(e.args)
    if (command.kind === 'usage') return { text: replyText(command, lastOutcome) }
    return { text: await serial(() => answer($, command)) }
  }).catch(() => ({ text: FAILED_TEXT }))

  // After each main-thread turn, and when a rate-limit window moves; subagents raise no measures.
  on('session.measure', async ($, e, next) => {
    fire(() => draw($))
    return next(e)
  })

  // The main loop's turn: the countdown is hidden while it runs and starts over when it ends. A
  // subagent's turn is none of the main conversation's cache. The turn's id, not a flag, says which
  // turn is running, so a turn queued right behind another is not lost.
  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      runningTurn = e.turnId
      fire(() => draw($))
    }
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      const turnId = e.turnId
      // `usage` is absent, or null over a JSON hop, when no response was counted
      const isWarm = warmedCache(e.reason, e.usage != null)
      fire(() => endTurn($, turnId, isWarm))
    }
    return next(e)
  })

  // The app connects after a headless session has started, and may leave again. The roster is
  // updated once the event has passed, so the draw waits for next().
  on('session.attach', async ($, e, next) => {
    const result = await next(e)
    fire(() => draw($))
    return result
  })

  on('session.detach', async ($, e, next) => {
    const result = await next(e)
    fire(() => draw($))
    return result
  })

  // /clear, /resume and /branch start another conversation under a new session id with no
  // session.start: its context is empty and its cache is another one.
  on('classic.SessionStart', { source: ['clear', 'resume', 'fork'] }, async ($, e, next) => {
    runningTurn = null
    fire(() => draw($))
    return next(e)
  }).catch(($, e, next) => next(e))
}
