// The mod as the owner meets it: the band above the prompt, the pane, the two buttons,
// /sup-run-progress and the polling, on the terminal and the desktop surfaces. The files under
// production/run-dashboard/ are answered from tests/fixtures.ts, which make_fixtures.py
// wrote with the real run_state.py; the clock is the kit's.
import type { On } from 'claude-code'
import { describe, expect, mock, test } from 'claude-code/testing'

import { FILES, NOW, PAGE, PORTS, RUNS, SESSIONS } from './fixtures'

const PLUGIN = 'sup-run-progress'
const PANE = 'sup-run-progress'
const ROOT = 'D:/fixture/project'
const DIR = `${ROOT}/production/run-dashboard/`
const SURFACES = ['terminal', 'desktop'] as const
const HOUR = 3600 * 1000
const STATE = (runId: string) => `runs/${runId}/state.js`

type World = {
  files: Record<string, string | undefined>
  session: { id: string }
  reads: string[]
  runs: string[][]
  toasts: string[]
  opened: string[]
  /** The names registered as slash commands, in order. */
  commands: string[]
  exitCode: number
  /** What `run_state.py serve` answers: its exit code and stdout. */
  serve: { exitCode: number; stdout: string }
  clock: ReturnType<typeof mock.clock>
}

const SERVE = ['python', 'tools/run_dashboard/run_state.py', 'serve']

// Everything the mod reaches beneath it, answered from memory: the engine in a test
// answers nothing on its own.
function world(on: On, session: string, now = NOW): World {
  const w: World = {
    files: { ...FILES }, session: { id: session }, reads: [], runs: [], toasts: [], opened: [], commands: [], exitCode: 0,
    serve: { exitCode: 1, stdout: '' },
    clock: mock.clock(on, { now }),
  }
  const rel = (path: string) => {
    const p = path.replace(/\\/g, '/')
    return p.startsWith(DIR) ? p.slice(DIR.length) : p
  }
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  on('session.end', ($, e) => ({ sessionId: e.sessionId }))
  on('session.id', () => ({ value: w.session.id }))
  on('session.root', () => ({ value: ROOT }))
  on('session.cwd', () => ({ value: ROOT }))
  on('command.register', ($, e) => {
    w.commands.push(e.name)
    return { value: { command: e.name } }
  })
  on('fs.read', ($, e) => {
    const key = rel(e.path)
    w.reads.push(key)
    const text = w.files[key]
    return text === undefined ? { deny: `ENOENT: no such file ${e.path}` } : { value: text }
  })
  on('fs.exists', ($, e) => ({ value: w.files[rel(e.path)] !== undefined }))
  on('ui.render', ($, e) => $.ui.resolve(e).Box({}))
  on('ui.open', ($, e) => {
    w.opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('ui.toast', ($, e) => {
    w.toasts.push(e.text)
    return { value: undefined }
  })
  on('process.run', ($, e) => {
    w.runs.push([...e.argv])
    const isServe = e.argv.join(' ') === SERVE.join(' ')
    const exitCode = isServe ? w.serve.exitCode : w.exitCode
    const stdout = isServe ? w.serve.stdout : ''
    return { value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  return w
}

const start = ($: any) => $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })

const band = (surface: (typeof SURFACES)[number], over: { bodyColumns?: number; hasSurvey?: boolean } = {}) => ({
  plugin: PLUGIN,
  surface,
  component: 'AbovePrompt' as const,
  props: {
    hasSurvey: over.hasSurvey ?? false, isCollapsed: false, isWorking: true, maxRows: 12, bodyColumns: over.bodyColumns ?? 120,
    scroll: { offset: 0, bodyRows: 12 }, view: {},
  },
})

const pane = (surface: (typeof SURFACES)[number]) => ({
  plugin: PLUGIN,
  surface,
  component: 'Pane' as const,
  requestId: PANE,
  props: {
    title: 'Прогін', isFocused: false, bodyColumns: 100, placement: 'dock' as const,
    scroll: { offset: 0, bodyRows: 60 }, view: {},
  },
})

const text = async (ui: any, key: string): Promise<string | undefined> => (await ui.find({ key }))?.text
const minutes = (runId: string) => `${Math.floor((PAGE[runId]?.workedMs ?? -1) / 60000)} хв`
const command = ($: any, args: string) =>
  $.command.run({ command: 'sup-run-progress', args, origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 120 } })

describe('the band above the prompt', () => {
  test("this session's live run: title, stage, page progress, units, wave, working time", async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const page = PAGE[RUNS.live]
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await text(ui, 'band-title')).toBe('Search redesign: plan B')
      const stats = (await text(ui, 'band-stats')) ?? ''
      expect(stats).toContain('Реалізація')
      expect(stats).toContain(`${page?.progress}%`)
      expect(stats).toContain(`задачі ${page?.tasksDone}/${page?.tasksTotal}`)
      expect(stats).toContain('хвиля 1–2/3')
      expect(stats).toContain(`⏱ ${minutes(RUNS.live)}`)
      expect(await ui.find({ key: 'band-other' })).toBeUndefined()
      expect(await ui.find({ key: 'band-wait' })).toBeUndefined()
      expect((await ui.find({ key: 'panel' }))?.text).toBe('Панель')
      expect((await ui.find({ key: 'dashboard' }))?.text).toBe('Дашборд')
      await ui.unmount()
    }
  })

  test('a run waiting for the owner says so on its own line, in its own colour', async ($, on) => {
    world(on, SESSIONS.waiting)
    await start($)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await text(ui, 'band-wait')).toBe('⏸ чекає на тебе: план у чаті — чекаю на «так»')
      const wait = await ui.find({ type: 'Text', text: /чекає на тебе/ })
      const stats = await ui.find({ type: 'Text', text: /План задач/ })
      expect(wait?.props.color).toBe('merged')
      expect(stats?.props.color).not.toBe(wait?.props.color)
      // the clock stands still while the owner thinks: working time is the page's 65 minutes
      expect(await text(ui, 'band-stats')).toContain('⏱ 1 год 05 хв')
      await ui.unmount()
    }
  })

  test("with no run of this session, the newest fresh run is shown as another session's", async ($, on) => {
    world(on, SESSIONS.none)
    await start($)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await text(ui, 'band-title')).toBe('Виправлення входу')
      expect(await text(ui, 'band-other')).toBe('інша сесія')
      await ui.unmount()
    }
  })

  test('no live run, or a survey up: the band draws nothing of its own', async ($, on) => {
    world(on, SESSIONS.none, NOW + 48 * HOUR)
    await start($)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ key: 'band-row' })).toBeUndefined()
      await ui.unmount()
    }
  })

  test('a run with no update for more than 2 h carries the stale badge; a fresh one does not', async ($, on) => {
    world(on, SESSIONS.live, NOW + 3 * HOUR)
    await start($)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      // the live fixture was last written 12 minutes before NOW
      expect(await text(ui, 'band-stale')).toBe('не оновлювався 3 год')
      expect((await ui.find({ type: 'Text', text: /не оновлювався/ }))?.props.color).toBe('warning')
      expect(await text(ui, 'band-title')).toBe('Search redesign: plan B')
      await ui.unmount()
    }
  })

  test('a fresh run carries no stale badge', async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ key: 'band-stale' })).toBeUndefined()
  })

  test('a survey holds the band', async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const ui = await $.ui.mount(band('terminal', { hasSurvey: true }))
    expect(await ui.find({ key: 'band-row' })).toBeUndefined()
  })

  test('a narrow band keeps stage and progress and drops the rest', async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const ui = await $.ui.mount(band('terminal', { bodyColumns: 60 }))
    expect(await text(ui, 'band-stats')).toBe('Реалізація · 51%')
  })

  test('a /clear keeps the run ours: the id before it still counts as this session', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    await $.session.end({ reason: 'clear', sessionId: SESSIONS.live, resume: { id: SESSIONS.live } })
    w.session.id = 'id-after-the-clear'
    await w.clock.advance(5000)
    const ui = await $.ui.mount(band('terminal'))
    expect(await text(ui, 'band-title')).toBe('Search redesign: plan B')
    expect(await ui.find({ key: 'band-other' })).toBeUndefined()
  })
})

describe('a write in flight', () => {
  test('a state.js that does not parse keeps the last good one; three in a row say so', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    const good = w.files[STATE(RUNS.live)] ?? ''
    w.files[STATE(RUNS.live)] = good.slice(0, 200)
    const ui = await $.ui.mount(band('terminal'))
    await w.clock.advance(5000)
    expect(await text(ui, 'band-stats')).toContain('Реалізація · 51%')
    expect(await ui.find({ key: 'band-error' })).toBeUndefined()
    await w.clock.advance(10000)
    expect(await text(ui, 'band-stats')).toContain('Реалізація · 51%')
    expect(await text(ui, 'band-error')).toContain('стан прогону не читається')
    w.files[STATE(RUNS.live)] = good
    await w.clock.advance(5000)
    expect(await ui.find({ key: 'band-error' })).toBeUndefined()
  })

  test('a registry.js that does not parse keeps the run on show', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    w.files['registry.js'] = (w.files['registry.js'] ?? '').slice(0, 120)
    await w.clock.advance(5000)
    const ui = await $.ui.mount(band('terminal'))
    expect(await text(ui, 'band-title')).toBe('Search redesign: plan B')
  })

  test("a state that belongs to another run is never shown under this run's name", async ($, on) => {
    const w = world(on, SESSIONS.live)
    w.files[STATE(RUNS.live)] = w.files[STATE(RUNS.waiting)]
    await start($)
    const ui = await $.ui.mount(band('terminal'))
    expect(await text(ui, 'band-error')).toContain('іншому прогону')
    expect(await ui.find({ key: 'band-stats' })).toBeUndefined()
  })
})

describe('polling', () => {
  const registryReads = (w: World) => w.reads.filter(r => r === 'registry.js').length

  test('every 5 s while a run is live', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    expect(registryReads(w)).toBe(1)
    await w.clock.advance(5000)
    expect(registryReads(w)).toBe(2)
    await w.clock.advance(10000)
    expect(registryReads(w)).toBe(4)
  })

  test('every 60 s otherwise', async ($, on) => {
    const w = world(on, SESSIONS.none, NOW + 48 * HOUR)
    await start($)
    expect(registryReads(w)).toBe(1)
    await w.clock.advance(55000)
    expect(registryReads(w)).toBe(1)
    await w.clock.advance(5000)
    expect(registryReads(w)).toBe(2)
  })

  test('files only: polling runs no process', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    await w.clock.advance(60000)
    expect(w.runs).toEqual([])
  })
})

describe('the buttons', () => {
  const press = async ($: any, key: string) => {
    const ui = await $.ui.mount(band('terminal'))
    await ui.press({ key })
    await ui.unmount()
  }
  const url = (port: number) => `http://localhost:${port}/dashboard.html?run=${RUNS.live}`

  test('Дашборд starts or reuses the server first, then opens the run page on the port it prints', async ($, on) => {
    const w = world(on, SESSIONS.live)
    w.serve = { exitCode: 0, stdout: 'http://localhost:61234/index.html  (already serving)\n' }
    await start($)
    await press($, 'dashboard')
    expect(w.runs).toEqual([SERVE, ['rundll32', 'url.dll,FileProtocolHandler', url(61234)]])
    expect(w.toasts).toEqual([])
  })

  test('when serve fails, the port comes from serve.pid', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    await press($, 'dashboard')
    expect(w.runs).toEqual([SERVE, ['rundll32', 'url.dll,FileProtocolHandler', url(PORTS.servePid)]])
  })

  test('when serve fails and there is no serve.pid, the port comes from whoami.json', async ($, on) => {
    const w = world(on, SESSIONS.live)
    w.files['serve.pid'] = undefined
    await start($)
    await press($, 'dashboard')
    expect(w.runs).toEqual([SERVE, ['rundll32', 'url.dll,FileProtocolHandler', url(PORTS.whoami)]])
  })

  test('no server and serve fails: a short note how to start one, and no page opened', async ($, on) => {
    const w = world(on, SESSIONS.live)
    w.files['serve.pid'] = undefined
    w.files['whoami.json'] = undefined
    await start($)
    await press($, 'dashboard')
    expect(w.runs).toEqual([SERVE])
    expect(w.toasts.join('\n')).toContain('run_state.py serve')
  })

  test('a failed open says so', async ($, on) => {
    const w = world(on, SESSIONS.live)
    w.serve = { exitCode: 0, stdout: 'http://localhost:61234/index.html\n' }
    w.exitCode = 1
    await start($)
    await press($, 'dashboard')
    expect(w.toasts.join('\n')).toContain(url(61234))
  })

  test('Панель opens the pane', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    await press($, 'panel')
    expect(w.opened).toEqual([PANE])
  })
})

describe('/sup-run-progress', () => {
  test('is registered at the start as /sup-run-progress, under no other name', async ($, on) => {
    const w = world(on, SESSIONS.live)
    await start($)
    expect(w.commands).toEqual(['sup-run-progress'])
  })

  test('hides and shows the band by hand', async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const ui = await $.ui.mount(band('terminal'))
    const hidden = await command($, '')
    expect(hidden.text).toContain('сховано')
    expect(hidden.text).toContain('/sup-run-progress поверне')
    expect(await ui.find({ key: 'band-row' })).toBeUndefined()
    const shown = await command($, '')
    expect(shown.text).toContain('Search redesign: plan B')
    expect(await ui.find({ key: 'band-row' })).toBeDefined()
    await command($, 'hide')
    await command($, 'hide')
    expect(await ui.find({ key: 'band-row' })).toBeUndefined()
    await command($, 'show')
    expect(await ui.find({ key: 'band-row' })).toBeDefined()
  })

  test('says when there is no live run, and how to use it', async ($, on) => {
    world(on, SESSIONS.none, NOW + 48 * HOUR)
    await start($)
    expect((await command($, 'show')).text).toContain('немає')
    expect((await command($, 'sideways')).text).toContain('/sup-run-progress [show|hide]')
  })
})

describe('the pane', () => {
  test('stages with status and time, units by wave, coverage, the blind check', async ($, on) => {
    world(on, SESSIONS.live)
    await start($)
    const page = PAGE[RUNS.live]
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(pane(surface))
      expect(await text(ui, 'pane-head')).toContain('Search redesign: plan B')
      const summary = (await text(ui, 'pane-summary')) ?? ''
      expect(summary).toContain(`${page?.progress}%`)
      expect(summary).toContain(page?.runClock ?? '?')
      expect(summary).toContain(page?.waitedClock ?? '?')

      const implement = (await text(ui, 'stage-implement')) ?? ''
      expect(implement).toContain('Реалізація')
      expect(implement).toContain('іде')
      expect(implement).toContain(page?.stageTimes.implement ?? '?')
      expect(await text(ui, 'stage-clarify')).toContain('пропущено')
      expect(await text(ui, 'stage-clarify')).toContain('звірено під час планування')
      expect(await text(ui, 'stage-review')).toContain('попереду')

      expect(await text(ui, 'wave-1')).toContain('Хвиля 1 — 3 паралельно')
      const t02 = (await text(ui, 'unit-T02')) ?? ''
      expect(t02).toContain('Індекс пошуку')
      expect(t02).toContain('на ревʼю')
      expect(t02).toContain(page?.taskTimes.T02 ?? '?')
      expect(t02).toContain('ремонтів 1')
      expect(t02).toContain('src/search/index.py · docs/search.md')
      expect(await text(ui, 'unit-T05')).toContain('не почато')
      expect(await text(ui, 'wave-3')).toContain('Хвиля 3')

      const cov = (await text(ui, 'pane-coverage')) ?? ''
      expect(cov).toContain(`${page?.coverage?.pct}%`)
      expect(cov).toContain(`${page?.coverage?.done} з ${page?.coverage?.live}`)

      expect(await text(ui, 'pane-blind')).toContain('Смуга показує поточну хвилю')
      const drift = await ui.find({ type: 'Text', text: /не перевірено в застосунку/ })
      expect(drift?.props.color).toBe('error')
      await ui.unmount()
    }
  })

  test('a waiting run: what it waits for and for how long; no blind block before the check', async ($, on) => {
    world(on, SESSIONS.waiting)
    await start($)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(pane(surface))
      const wait = (await text(ui, 'pane-wait')) ?? ''
      expect(wait).toContain('Подивись план і скажи, чи йти далі')
      expect(wait).toContain('план у чаті — чекаю на «так»')
      expect(wait).toContain(PAGE[RUNS.waiting]?.waitClock ?? '?')
      expect(await ui.find({ key: 'pane-blind' })).toBeUndefined()
      expect(await text(ui, 'pane-coverage')).toContain('—')
      await ui.unmount()
    }
  })

  test('no live run: the pane says so', async ($, on) => {
    world(on, SESSIONS.none, NOW + 48 * HOUR)
    await start($)
    const ui = await $.ui.mount(pane('terminal'))
    expect(await text(ui, 'pane-empty')).toContain('немає')
  })
})
