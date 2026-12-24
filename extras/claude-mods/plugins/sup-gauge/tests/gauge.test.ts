// The gauge through the engine: where it draws (the app, a terminal with and without a status
// line of its own, a session nobody sees), what the line says after a measure, a turn and a timer
// tick, the cache countdown, a restart and /clear, /sup-gauge on and off, and the failure of every read.
// The test's hooks stand for the engine: an in-memory store, settings, surfaces, usage and status
// line. Expected texts are written out here, not computed by the functions under test.
import type { On, RenderSurface } from 'claude-code'
import type { Engine, MockClock } from 'claude-code/testing'
import { describe, expect, mock, test } from 'claude-code/testing'

const ROOT = 'D:/fixture/project'
// A real clock reads about 1.8e12 ms; marks days in the past must stay positive.
const NOW = 1_800_000_000_000
const SECOND = 1_000
const MINUTE = 60_000
const DAY = 24 * 60 * MINUTE
const TICK = 30 * SECOND
const SID = 'sess-1'
const YELLOW = '\u{1F7E1}'
const RED = '\u{1F534}'
const STATUS_LINE = { statusLine: { type: 'command', command: 'bash ~/.claude/statusline-command.sh' } }
const CALM = 'Контекст 10% · 5 год 10% · 7 дн 10%'

type Limit = { kind: string; percentUsed: number }
type Usage = {
  startedAt: number
  context: { tokens?: number; window: number; percent?: number }
  rateLimits: Limit[]
}

/** What `$.session.usage()` answers for these figures; a figure left out is one the engine lacks. */
function usageOf(context?: number, fiveHour?: number, sevenDay?: number, more: Limit[] = []): Usage {
  const rateLimits: Limit[] = []
  if (fiveHour !== undefined) rateLimits.push({ kind: 'five_hour', percentUsed: fiveHour })
  if (sevenDay !== undefined) rateLimits.push({ kind: 'seven_day', percentUsed: sevenDay })
  rateLimits.push(...more)
  return {
    startedAt: NOW,
    context: context === undefined ? { window: 1_000_000 } : { tokens: context * 10_000, window: 1_000_000, percent: context },
    rateLimits,
  }
}

type World = ReturnType<typeof makeWorld>

function makeWorld(on: On) {
  const clock: MockClock = mock.clock(on, { now: NOW })
  const w = {
    clock,
    surfaces: ['desktop'] as RenderSurface[],
    settings: {} as Record<string, unknown>,
    settingsError: undefined as string | undefined,
    usage: usageOf(10, 10, 10),
    usageError: undefined as string | undefined,
    sessionId: SID,
    store: {} as Record<string, unknown>,
    storeReadError: undefined as string | undefined,
    storeWriteError: undefined as string | undefined,
    commandError: undefined as string | undefined,
    /** Every `$.ui.status` call, in order; undefined is a clear. */
    statuses: [] as (string | undefined)[],
    commands: [] as { name: string; description?: string; argumentHint?: string; immediate?: true }[],
    debug: [] as string[],
    surfaceReads: 0,
    flagReads: 0,
    usageReads: 0,
    settingsReads: 0,
    /** Calls the gauge must never make: the network, files, processes, prompts, toasts. */
    forbidden: [] as string[],
  }

  // The events the test raises, answered as the engine's own bottom does.
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  on('session.attach', (_$, e) => ({ clientId: e.clientId }))
  on('session.detach', (_$, e) => ({ clientId: e.clientId }))
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_$, e) => ({ text: e.answer }))
  on('classic.SessionStart', () => ({}))

  // What the gauge asks of the engine.
  on('session.surfaces', () => {
    w.surfaceReads += 1
    return { value: w.surfaces }
  })
  on('session.id', () => ({ value: w.sessionId }))
  on('session.usage', () => {
    w.usageReads += 1
    return w.usageError === undefined ? { value: w.usage } : { deny: w.usageError }
  })
  on('settings.read', () => {
    w.settingsReads += 1
    return w.settingsError === undefined ? { value: w.settings } : { deny: w.settingsError }
  })
  on('store.get', (_$, e) => {
    if (e.key === 'enabled') w.flagReads += 1
    if (w.storeReadError !== undefined && e.key === 'enabled') return { deny: w.storeReadError }
    return { value: w.store[e.key] }
  })
  on('store.set', (_$, e) => {
    if (w.storeWriteError !== undefined) return { deny: w.storeWriteError }
    w.store[e.key] = JSON.parse(JSON.stringify(e.value))
    return { value: undefined }
  })
  on('store.delete', (_$, e) => {
    delete w.store[e.key]
    return { value: undefined }
  })
  on('store.keys', () => ({ value: Object.keys(w.store) }))
  on('ui.status', (_$, e) => {
    w.statuses.push(e.text)
    return { value: undefined }
  })
  on('ui.log', (_$, e) => {
    w.debug.push(e.text)
    return { value: undefined }
  })
  on('command.register', (_$, e) => {
    if (w.commandError !== undefined) return { deny: w.commandError }
    const entry: { name: string; description?: string; argumentHint?: string; immediate?: true } = { name: e.name }
    if (e.description !== undefined) entry.description = e.description
    if (e.argumentHint !== undefined) entry.argumentHint = e.argumentHint
    if (e.immediate !== undefined) entry.immediate = e.immediate
    w.commands.push(entry)
    return { value: { command: e.name } }
  })

  // What it must never do.
  on('http.fetch', () => {
    w.forbidden.push('http.fetch')
    return { deny: 'the gauge does not use the network' }
  })
  on('process.run', () => {
    w.forbidden.push('process.run')
    return { deny: 'the gauge starts no process' }
  })
  on('fs.read', () => {
    w.forbidden.push('fs.read')
    return { deny: 'the gauge reads no file' }
  })
  on('fs.write', () => {
    w.forbidden.push('fs.write')
    return { deny: 'the gauge writes no file' }
  })
  on('prompt.submit', () => {
    w.forbidden.push('prompt.submit')
    return { drop: 'the gauge sends no prompt' }
  })
  on('ui.toast', () => {
    w.forbidden.push('ui.toast')
    return { value: undefined }
  })
  return w
}

async function flush(w: World): Promise<void> {
  for (let i = 0; i < 10; i++) await w.clock.settle()
}

/** Moves the mocked clock, so the 30 s timer ticks as it comes due, and lets the draws finish. */
async function tick(w: World, ms = TICK): Promise<void> {
  await w.clock.advance(ms)
  await flush(w)
}

async function start($: Engine, w: World): Promise<void> {
  const isTerminal = w.surfaces[0] === 'terminal'
  await $.session.start({ cwd: ROOT, surface: isTerminal ? 'terminal' : null, isInteractive: isTerminal })
  await flush(w)
}

async function measure($: Engine, w: World): Promise<void> {
  const { context, rateLimits } = w.usage
  await $.session.measure({ context, rateLimits, changed: ['context', 'rateLimits'] })
  await flush(w)
}

async function turnStart($: Engine, w: World, turnId: string, agentId?: string): Promise<void> {
  await $.turn.start(agentId === undefined ? { text: 'go', turnId } : { text: 'go', turnId, agentId })
  await flush(w)
}

type TurnEnding = {
  agentId?: string
  reason?: 'answer' | 'aborted' | 'error'
  /** Whether the engine counted a response for the turn: a real count, no field at all, or a null. */
  usage?: 'some' | 'none' | 'null'
}

async function turnEnd($: Engine, w: World, turnId: string, ending: TurnEnding = {}): Promise<void> {
  const reason = ending.reason ?? 'answer'
  const usage = { input_tokens: 10, output_tokens: 5, cache_read_input_tokens: 100, cache_creation_input_tokens: 0, model: 'test-model' }
  await $.turn.complete({
    answer: 'done',
    durationMs: 1_000,
    isAborted: reason === 'aborted',
    turnId,
    reason,
    ...(ending.agentId === undefined ? {} : { agentId: ending.agentId }),
    // a null is how a JSON hop may spell "no usage"; the type says undefined
    ...(ending.usage === 'some' ? { usage } : ending.usage === 'null' ? { usage: null as unknown as undefined } : {}),
  })
  await flush(w)
}

/** One whole turn of the main loop, from its start to its end. */
async function turn($: Engine, w: World, turnId: string): Promise<void> {
  await turnStart($, w, turnId)
  await turnEnd($, w, turnId)
}

async function gauge($: Engine, w: World, args = ''): Promise<string | undefined> {
  const result = await $.command.run({
    command: 'sup-gauge',
    args,
    origin: { kind: 'composer' },
    presentation: { isFullscreen: false, columns: 120 },
  })
  await flush(w)
  return result.text
}

/** The line that is pinned now: the last text the gauge pushed, undefined after a clear. */
const pinned = (w: World): string | undefined => w.statuses.at(-1)

/** The texts pushed so far, clears left out. */
const shown = (w: World): string[] => w.statuses.filter((s): s is string => s !== undefined)

describe('where it draws', () => {
  for (const [label, settings] of [
    ['no status line in the settings', {}],
    ['a status line in the settings', STATUS_LINE],
  ] as const) {
    test(`the app shows the line, with ${label}`, async ($, on) => {
      const w = makeWorld(on)
      w.settings = settings
      w.usage = usageOf(45, 32, 12)
      await start($, w)
      expect(w.statuses).toEqual([`Контекст 45% ${YELLOW} · 5 год 32% · 7 дн 12%`])
      // the app alone never needs the settings
      expect(w.settingsReads).toBe(0)
      expect(w.forbidden).toEqual([])
    })
  }

  test('a terminal with no status line of its own shows the line', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal']
    w.usage = usageOf(45, 32, 12)
    await start($, w)
    expect(w.statuses).toEqual([`Контекст 45% ${YELLOW} · 5 год 32% · 7 дн 12%`])
    expect(w.settingsReads).toBeGreaterThan(0)
  })

  test('a terminal with a status line of its own shows nothing, however the session goes', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal']
    w.settings = STATUS_LINE
    w.usage = usageOf(65, 95, 75)
    await start($, w)
    await measure($, w)
    await turn($, w, 't1')
    await tick(w, 5 * MINUTE)
    // the rule was applied (the settings were read), not skipped
    expect(w.settingsReads).toBeGreaterThan(0)
    expect(shown(w)).toEqual([])
    expect(pinned(w)).toBeUndefined()
  })

  test('the rule is read again as the session goes, so a status line added later takes the gauge off', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal']
    await start($, w)
    expect(pinned(w)).toBe(CALM)
    w.settings = STATUS_LINE
    await tick(w)
    expect(pinned(w)).toBeUndefined()
    w.settings = {}
    await tick(w)
    expect(pinned(w)).toBe(CALM)
  })

  test('a terminal that shares the session with the app keeps the terminal rule', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal', 'desktop']
    w.settings = STATUS_LINE
    await start($, w)
    await measure($, w)
    expect(shown(w)).toEqual([])
    w.settings = {}
    await tick(w)
    expect(pinned(w)).toBe(CALM)
  })

  test('a session nobody sees shows nothing and reads nothing', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = []
    await start($, w)
    await measure($, w)
    await turn($, w, 't1')
    // it looked at where the session is drawn, found nowhere, and read no usage
    expect(w.surfaceReads).toBeGreaterThan(0)
    expect(shown(w)).toEqual([])
    expect(w.usageReads).toBe(0)
  })

  test('the first draw clears whatever an earlier load of the gauge may have left pinned', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = []
    await start($, w)
    expect(w.statuses).toEqual([undefined])
  })

  test('the phone and the editor get nothing', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['mobile', 'vscode']
    await start($, w)
    await measure($, w)
    expect(w.surfaceReads).toBeGreaterThan(0)
    expect(shown(w)).toEqual([])
    expect(w.usageReads).toBe(0)
  })

  test('the app that attaches after the start gets the line at once, and loses it when it leaves', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = []
    await start($, w)
    expect(shown(w)).toEqual([])
    w.surfaces = ['desktop']
    await $.session.attach({ surface: 'desktop', clientId: 'desktop:default' })
    await flush(w)
    expect(pinned(w)).toBe(CALM)
    w.surfaces = []
    await $.session.detach({ surface: 'desktop', clientId: 'desktop:default', reason: 'detach' })
    await flush(w)
    expect(pinned(w)).toBeUndefined()
  })
})

describe('what the line shows', () => {
  test('the context turns yellow at 40 and red at 60', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    for (const [percent, text] of [
      [39, 'Контекст 39%'],
      [40, `Контекст 40% ${YELLOW}`],
      [59, `Контекст 59% ${YELLOW}`],
      [60, `Контекст 60% ${RED}`],
      [97, `Контекст 97% ${RED}`],
      [12, 'Контекст 12%'],
    ] as const) {
      w.usage = usageOf(percent)
      await measure($, w)
      expect(pinned(w)).toBe(text)
    }
  })

  test('a limit turns yellow at 70 and red at 90, the five-hour and the weekly one alike', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    for (const [percent, mark] of [
      [69, ''],
      [70, ` ${YELLOW}`],
      [89, ` ${YELLOW}`],
      [90, ` ${RED}`],
      [100, ` ${RED}`],
    ] as const) {
      w.usage = usageOf(undefined, percent, percent)
      await measure($, w)
      expect(pinned(w)).toBe(`5 год ${percent}%${mark} · 7 дн ${percent}%${mark}`)
    }
  })

  test('every figure has its own colour', async ($, on) => {
    const w = makeWorld(on)
    w.usage = usageOf(63, 72, 12)
    await start($, w)
    expect(pinned(w)).toBe(`Контекст 63% ${RED} · 5 год 72% ${YELLOW} · 7 дн 12%`)
  })

  test('a segment the engine has no figure for is left out, and a line with no figure is no line', async ($, on) => {
    const w = makeWorld(on)
    w.usage = usageOf()
    await start($, w)
    expect(pinned(w)).toBeUndefined()
    w.usage = usageOf(undefined, 20)
    await measure($, w)
    expect(pinned(w)).toBe('5 год 20%')
    w.usage = usageOf(5, undefined, 8)
    await measure($, w)
    expect(pinned(w)).toBe('Контекст 5% · 7 дн 8%')
    w.usage = usageOf(undefined, undefined, undefined, [{ kind: 'spend_limit', percentUsed: 99 }])
    await measure($, w)
    expect(pinned(w)).toBeUndefined()
  })

  test('a line that did not change is not pushed again', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await measure($, w)
    await measure($, w)
    await tick(w, 5 * MINUTE)
    expect(w.statuses).toEqual([CALM])
  })

  test('a figure that moves is shown at the next measure', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    w.usage = usageOf(46, 11, 10)
    await measure($, w)
    expect(w.statuses).toEqual([CALM, `Контекст 46% ${YELLOW} · 5 год 11% · 7 дн 10%`])
  })

  test('the timer picks up a figure that no measure announced', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    w.usage = usageOf(10, 10, 83)
    await tick(w)
    expect(pinned(w)).toBe(`Контекст 10% · 5 год 10% · 7 дн 83% ${YELLOW}`)
  })
})

describe('the cache countdown', () => {
  test('starts at the end of a turn and runs down on the timer', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    expect(pinned(w)).toBe(CALM)
    await turn($, w, 't1')
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
    expect(w.store['turn:sess-1']).toBe(NOW)
    await tick(w)
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
    await tick(w)
    expect(pinned(w)).toBe(`${CALM} · кеш 59 хв`)
    await tick(w, 20 * MINUTE - MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш 40 хв`)
    await tick(w, 39 * MINUTE + 30 * SECOND)
    expect(pinned(w)).toBe(`${CALM} · кеш 1 хв`)
    await tick(w, 30 * SECOND)
    expect(pinned(w)).toBe(`${CALM} · кеш холодний`)
    await tick(w, 30 * MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш холодний`)
  })

  test('is hidden while a turn runs, which keeps the cache warm, and starts over when it ends', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turn($, w, 't1')
    await tick(w, 30 * MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш 30 хв`)
    await turnStart($, w, 't2')
    expect(pinned(w)).toBe(CALM)
    await tick(w, 90 * MINUTE)
    expect(pinned(w)).toBe(CALM)
    await turnEnd($, w, 't2')
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
  })

  test('a turn that was interrupted counts too', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turnStart($, w, 't1')
    await turnEnd($, w, 't1', { reason: 'aborted' })
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
  })

  test('a turn that failed before any response leaves the countdown where it was', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turn($, w, 't1')
    await tick(w, 10 * MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш 50 хв`)
    for (const [i, usage] of (['none', 'null'] as const).entries()) {
      await turnStart($, w, `fail-${i}`)
      expect(pinned(w)).toBe(CALM)
      await turnEnd($, w, `fail-${i}`, { reason: 'error', usage })
      // the turn is over, so the countdown is back, and it did not start over
      expect(pinned(w)).toBe(`${CALM} · кеш 50 хв`)
    }
    expect(w.store['turn:sess-1']).toBe(NOW)
  })

  test('a failed first turn leaves no countdown at all', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turnStart($, w, 't1')
    await turnEnd($, w, 't1', { reason: 'error' })
    expect(pinned(w)).toBe(CALM)
    expect(w.store['turn:sess-1']).toBeUndefined()
  })

  test('a turn that failed after a response did warm the cache', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turnStart($, w, 't1')
    await turnEnd($, w, 't1', { reason: 'error', usage: 'some' })
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
    expect(w.store['turn:sess-1']).toBe(NOW)
  })

  test('a subagent turn does not touch it', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turnStart($, w, 'sub-1', 'agent-7')
    await turnEnd($, w, 'sub-1', { agentId: 'agent-7' })
    expect(pinned(w)).toBe(CALM)
    expect(w.store['turn:sess-1']).toBeUndefined()
    await turn($, w, 't1')
    await tick(w, 10 * MINUTE)
    await turnStart($, w, 'sub-2', 'agent-7')
    await turnEnd($, w, 'sub-2', { agentId: 'agent-7' })
    expect(pinned(w)).toBe(`${CALM} · кеш 50 хв`)
  })

  test('a turn queued right behind another keeps the countdown hidden', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turnStart($, w, 't1')
    // the next turn starts before the first one's end has been handled
    await $.turn.start({ text: 'next', turnId: 't2' })
    await $.turn.complete({ answer: 'done', durationMs: 1_000, isAborted: false, turnId: 't1', reason: 'answer' })
    await flush(w)
    expect(pinned(w)).toBe(CALM)
    await turnEnd($, w, 't2')
    expect(pinned(w)).toBe(`${CALM} · кеш 60 хв`)
  })

  test('follows the lifetime option, 5 minutes for an API key', { options: { cacheMinutes: 5 } }, async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await turn($, w, 't1')
    expect(pinned(w)).toBe(`${CALM} · кеш 5 хв`)
    await tick(w, 2 * MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш 3 хв`)
    await tick(w, 3 * MINUTE)
    expect(pinned(w)).toBe(`${CALM} · кеш холодний`)
  })

  test('has no marker, cold or not', async ($, on) => {
    const w = makeWorld(on)
    w.usage = usageOf(5, 5, 5)
    await start($, w)
    await turn($, w, 't1')
    await tick(w, 2 * 60 * MINUTE)
    expect(pinned(w)).toBe('Контекст 5% · 5 год 5% · 7 дн 5% · кеш холодний')
  })
})

describe('after a restart or a /clear', () => {
  test('a restart goes on from the stored turn mark', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:sess-1'] = NOW - 20 * MINUTE
    await start($, w)
    expect(pinned(w)).toBe(`${CALM} · кеш 40 хв`)
  })

  test('a stored mark older than the lifetime reads as a cold cache', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:sess-1'] = NOW - 3 * DAY
    await start($, w)
    expect(pinned(w)).toBe(`${CALM} · кеш холодний`)
  })

  test('the marks of other sessions are not this session\'s', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:sess-9'] = NOW - 2 * MINUTE
    await start($, w)
    expect(pinned(w)).toBe(CALM)
  })

  test('/clear starts a session with no countdown and drops the old figures at once', async ($, on) => {
    const w = makeWorld(on)
    w.usage = usageOf(64, 20, 20)
    await start($, w)
    await turn($, w, 't1')
    expect(pinned(w)).toBe(`Контекст 64% ${RED} · 5 год 20% · 7 дн 20% · кеш 60 хв`)
    w.sessionId = 'sess-2'
    w.usage = usageOf(undefined, 20, 20)
    await $.classic.SessionStart({ source: 'clear' })
    await flush(w)
    expect(pinned(w)).toBe('5 год 20% · 7 дн 20%')
    await turn($, w, 't2')
    expect(pinned(w)).toBe('5 год 20% · 7 дн 20% · кеш 60 хв')
    expect(w.store['turn:sess-2']).toBe(NOW)
  })

  test('a resumed session finds its own mark', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:sess-5'] = NOW - 15 * MINUTE
    await start($, w)
    expect(pinned(w)).toBe(CALM)
    w.sessionId = 'sess-5'
    await $.classic.SessionStart({ source: 'resume' })
    await flush(w)
    expect(pinned(w)).toBe(`${CALM} · кеш 45 хв`)
  })

  test('the start prunes the marks of other sessions that are a week old or unreadable, and nothing else', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:old'] = NOW - 8 * DAY
    w.store['turn:junk'] = 'x'
    w.store['turn:recent'] = NOW - DAY
    w.store['turn:sess-1'] = NOW - 9 * DAY
    w.store.enabled = true
    await start($, w)
    expect(Object.keys(w.store).sort()).toEqual(['enabled', 'turn:recent', 'turn:sess-1'])
  })
})

describe('/sup-gauge', () => {
  test('is registered at the start, to run at once even while Claude works', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    expect(w.commands).toHaveLength(1)
    expect(w.commands[0]?.name).toBe('sup-gauge')
    expect(w.commands[0]?.description).toContain('/sup-gauge on')
    expect(w.commands[0]?.description).toContain('/sup-gauge off')
    expect(w.commands[0]?.argumentHint).toBe('[on|off]')
    expect(w.commands[0]?.immediate).toBe(true)
  })

  test('the gauge still works when the command cannot be registered', async ($, on) => {
    const w = makeWorld(on)
    w.commandError = 'the name is taken'
    await start($, w)
    expect(w.commands).toEqual([])
    expect(pinned(w)).toBe(CALM)
    expect(w.debug.some(line => line.includes('/sup-gauge was not registered'))).toBe(true)
  })

  test('off takes the line away for good and says so', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    expect(pinned(w)).toBe(CALM)
    expect(await gauge($, w, 'off')).toBe('Датчик вимкнено на цій машині. /sup-gauge on вмикає його знову.')
    expect(pinned(w)).toBeUndefined()
    expect(w.store.enabled).toBe(false)
    w.usage = usageOf(70, 95, 95)
    await measure($, w)
    await turn($, w, 't1')
    await tick(w, 5 * MINUTE)
    expect(pinned(w)).toBeUndefined()
    expect(shown(w)).toEqual([CALM])
  })

  test('on brings it back and says what the line reads', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await gauge($, w, 'off')
    expect(await gauge($, w, 'on')).toBe(`Датчик увімкнено на цій машині. У рядку стану зараз: «${CALM}»`)
    expect(pinned(w)).toBe(CALM)
    expect(w.store.enabled).toBe(true)
  })

  test('without an argument it reports the state, on or off', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    expect(await gauge($, w)).toBe(`Датчик увімкнено на цій машині. У рядку стану зараз: «${CALM}»`)
    await gauge($, w, 'вимкнути')
    expect(await gauge($, w)).toBe('Датчик вимкнено на цій машині. /sup-gauge on вмикає його знову.')
    expect(await gauge($, w, 'status')).toBe('Датчик вимкнено на цій машині. /sup-gauge on вмикає його знову.')
  })

  test('a mistake gets the usage and changes nothing', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    const reply = await gauge($, w, 'toggle')
    expect(reply).toContain('Використання: /sup-gauge on вмикає датчик')
    expect(pinned(w)).toBe(CALM)
    expect(w.store.enabled).toBeUndefined()
  })

  test('is off at the start when the store says it was turned off', async ($, on) => {
    const w = makeWorld(on)
    w.store.enabled = false
    await start($, w)
    await measure($, w)
    // the switch was read, found off, and nothing else was read
    expect(w.flagReads).toBeGreaterThan(0)
    expect(shown(w)).toEqual([])
    expect(w.usageReads).toBe(0)
    expect(w.surfaceReads).toBe(0)
  })

  test('another session\'s switch reaches this one on the next tick', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    expect(pinned(w)).toBe(CALM)
    w.store.enabled = false
    await tick(w)
    expect(pinned(w)).toBeUndefined()
    w.store.enabled = true
    await tick(w)
    expect(pinned(w)).toBe(CALM)
  })

  test('on in a terminal that has a status line says the gauge is not drawn there', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal']
    w.settings = STATUS_LINE
    await start($, w)
    const reply = await gauge($, w, 'on')
    expect(reply).toBe(
      'Датчик увімкнено на цій машині. Тут його не видно: у налаштуваннях є statusLine, а в терміналі датчик малюється лише без нього. У застосунку Claude він показується завжди.',
    )
    expect(w.store.enabled).toBe(true)
  })

  test('says so when there is nothing to show yet', async ($, on) => {
    const w = makeWorld(on)
    w.usage = usageOf()
    await start($, w)
    expect(await gauge($, w)).toBe('Датчик увімкнено на цій машині. Даних ще немає: вони з’являться після першої відповіді Claude.')
  })

  test('says so when the session is shown nowhere', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = []
    await start($, w)
    expect(await gauge($, w)).toContain('сесія зараз ніде не відображається')
  })

  test('a switch that cannot be saved is reported and leaves the gauge as it was', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    w.storeWriteError = 'disk full'
    const reply = await gauge($, w, 'off')
    expect(reply).toContain('Не вдалося зберегти перемикач')
    expect(reply).toContain('disk full')
    expect(reply).toContain('Датчик лишається увімкненим.')
    expect(pinned(w)).toBe(CALM)
  })
})

describe('when a read fails', () => {
  test('usage that cannot be read leaves the countdown, and /sup-gauge names the error until it recovers', async ($, on) => {
    const w = makeWorld(on)
    w.store['turn:sess-1'] = NOW - 5 * MINUTE
    w.usageError = 'usage unavailable'
    await start($, w)
    expect(pinned(w)).toBe('кеш 55 хв')
    const sick = await gauge($, w)
    expect(sick).toContain('Остання помилка читання: usage: ')
    expect(sick).toContain('usage unavailable')
    w.usageError = undefined
    await tick(w)
    expect(pinned(w)).toBe(`${CALM} · кеш 55 хв`)
    expect(await gauge($, w)).not.toContain('Остання помилка')
  })

  test('settings that cannot be read keep a terminal quiet, since its own line must not be doubled', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal']
    w.settingsError = 'settings unavailable'
    await start($, w)
    expect(shown(w)).toEqual([])
    const reply = await gauge($, w)
    expect(reply).toContain('не вдалося прочитати налаштування')
    expect(reply).toContain('Остання помилка читання: settings: ')
    expect(reply).toContain('settings unavailable')
  })

  test('settings that cannot be read do not matter to the app', async ($, on) => {
    const w = makeWorld(on)
    w.settingsError = 'settings unavailable'
    await start($, w)
    expect(pinned(w)).toBe(CALM)
  })

  test('a switch that cannot be read counts as on', async ($, on) => {
    const w = makeWorld(on)
    w.storeReadError = 'store unavailable'
    await start($, w)
    expect(pinned(w)).toBe(CALM)
  })

  test('a failed read goes to the debug log once, never to a toast', async ($, on) => {
    const w = makeWorld(on)
    w.usageError = 'usage unavailable'
    await start($, w)
    await tick(w, 5 * MINUTE)
    expect(w.debug.filter(line => line.includes('usage unavailable'))).toHaveLength(1)
    expect(w.debug[0]).toContain('sup-gauge')
    expect(w.forbidden).toEqual([])
  })

  test('a failure that comes back after a recovery is logged again', async ($, on) => {
    const w = makeWorld(on)
    w.usageError = 'usage unavailable'
    await start($, w)
    w.usageError = undefined
    await tick(w)
    w.usageError = 'usage unavailable'
    await tick(w)
    expect(w.debug.filter(line => line.includes('usage unavailable'))).toHaveLength(2)
  })
})

describe('a restart of the module', () => {
  test('a second session.start does not start a second timer', async ($, on) => {
    const w = makeWorld(on)
    await start($, w)
    await start($, w)
    const before = w.usageReads
    await tick(w)
    expect(w.usageReads).toBe(before + 1)
  })
})

describe('what it never does', () => {
  test('no network, no file, no process, no prompt, no toast, in a session that uses every path', async ($, on) => {
    const w = makeWorld(on)
    w.surfaces = ['terminal', 'desktop']
    await start($, w)
    w.usage = usageOf(72, 96, 81)
    await measure($, w)
    await turn($, w, 't1')
    await turnStart($, w, 'sub', 'agent-1')
    await turnEnd($, w, 'sub', { agentId: 'agent-1' })
    w.settings = STATUS_LINE
    await tick(w, 2 * MINUTE)
    w.settings = {}
    w.usageError = 'boom'
    await tick(w, 2 * MINUTE)
    w.usageError = undefined
    await $.session.attach({ surface: 'mobile', clientId: 'mobile:1' })
    await $.classic.SessionStart({ source: 'clear' })
    await gauge($, w, 'off')
    await gauge($, w, 'on')
    await gauge($, w, 'nonsense')
    await tick(w, 90 * MINUTE)
    expect(w.forbidden).toEqual([])
  })
})
