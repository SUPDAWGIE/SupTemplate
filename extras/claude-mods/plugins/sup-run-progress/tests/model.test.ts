// The pure half of the mod: parsing the dashboard files, choosing the run, and the
// progress and working-time arithmetic, checked against what the dashboard page itself
// computes for the same files (tests/fixtures.ts, written by tests/make_fixtures.py).
import { describe, expect, test } from 'claude-code/testing'

import {
  STAGE_LABELS,
  STAGE_WEIGHT,
  TASK_LABELS,
  WAIT_LABELS,
  activeStage,
  bandStats,
  coverage,
  dashboardPort,
  dashboardUrl,
  dur,
  isWaiting,
  parseWindowJs,
  pickRun,
  progress,
  registryEntries,
  runNow,
  runTimes,
  staleBadge,
  stageClock,
  stageLabel,
  stageWeight,
  toRunState,
  unitClock,
  waitSpans,
  waitText,
  waveSpan,
} from '../hooks/model'
import { FILES, NOW, PAGE, PAGE_LABELS, PORTS, RUNS, SESSIONS } from './fixtures'

const HOUR = 3600 * 1000
const stateText = (runId: string) => FILES[`runs/${runId}/state.js`] ?? ''
const stateOf = (runId: string) => {
  const s = toRunState(parseWindowJs(stateText(runId), 'STATE'))
  if (s === null) throw new Error(`fixture ${runId} did not normalize`)
  return s
}
const entries = () => registryEntries(parseWindowJs(FILES['registry.js'] ?? '', 'REGISTRY'))

describe('parsing', () => {
  test('every fixture file parses with its window prefix stripped', () => {
    const reg = parseWindowJs(FILES['registry.js'] ?? '', 'REGISTRY') as { runs: unknown[] }
    expect(reg.runs).toHaveLength(5)
    for (const runId of Object.values(RUNS)) {
      const raw = parseWindowJs(stateText(runId), 'STATE') as { runId: string }
      expect(raw.runId).toBe(runId)
    }
  })

  test('a write in flight does not parse; a BOM and a trailing semicolon do', () => {
    const text = stateText(RUNS.live)
    expect(() => parseWindowJs(text.slice(0, Math.floor(text.length / 2)), 'STATE')).toThrow()
    expect(() => parseWindowJs('', 'STATE')).toThrow()
    const raw = parseWindowJs(`﻿${text.trimEnd()};\n`, 'STATE') as { runId: string }
    expect(raw.runId).toBe(RUNS.live)
  })

  test('registry entries keep the fields the choice needs', () => {
    const list = entries()
    expect(list.map(e => e.runId)).toEqual([RUNS.stale, RUNS.finished, RUNS.live, RUNS.waiting, RUNS.other])
    const stale = list.find(e => e.runId === RUNS.stale)
    expect(stale?.sessionId).toBeUndefined()
    expect(list.find(e => e.runId === RUNS.finished)?.status).toBe('finished')
    expect(list.find(e => e.runId === RUNS.live)?.title).toBe('Search redesign: plan B')
  })

  test('a run id that is not a plain name never becomes a path', () => {
    const list = registryEntries({ runs: [{ runId: '../../secrets', status: 'active' }, { runId: 'ok-run--1', status: 'active' }] })
    expect(list.map(e => e.runId)).toEqual(['ok-run--1'])
    expect(registryEntries({})).toEqual([])
    expect(registryEntries(null)).toEqual([])
  })

  test('the state keeps stages, units by wave, the waits and the blind check', () => {
    const s = stateOf(RUNS.live)
    expect(s.title).toBe('Search redesign: plan B')
    expect(s.stages.map(x => x.id)).toEqual(Object.keys(PAGE_LABELS.STAGE_LABELS))
    expect(s.tasks.map(t => `${t.id}:${t.wave}`)).toEqual(['T01:1', 'T02:1', 'T03:1', 'T04:2', 'T05:3'])
    expect(s.tasks.find(t => t.id === 'T02')?.repairs).toBe(1)
    expect(s.tasks.find(t => t.id === 'T02')?.zone).toEqual(['src/search/index.py', 'docs/search.md'])
    expect(s.waits).toHaveLength(2)
    expect(s.waiting).toBeNull()
    expect(s.blind?.findings.map(f => f.drift)).toEqual([true, false])
    expect(stateOf(RUNS.waiting).waiting).toMatchObject({ kind: 'plan', note: 'план у чаті — чекаю на «так»' })
    expect(stateOf(RUNS.waiting).blind).toBeNull()
    expect(toRunState('junk')).toBeNull()
  })
})

describe('which run', () => {
  test("this session's unfinished run wins over a newer run of another session", () => {
    expect(pickRun(entries(), [SESSIONS.live], NOW)).toEqual({ entry: expect.objectContaining({ runId: RUNS.live }), isOwn: true })
    expect(pickRun(entries(), [SESSIONS.waiting], NOW)?.entry.runId).toBe(RUNS.waiting)
  })

  test("otherwise the newest unfinished run of the last 24 h, marked as another session's", () => {
    expect(pickRun(entries(), [SESSIONS.none], NOW)).toEqual({ entry: expect.objectContaining({ runId: RUNS.other }), isOwn: false })
    // a session whose only run is finished does not own anything
    expect(pickRun(entries(), [SESSIONS.finished], NOW)).toEqual({ entry: expect.objectContaining({ runId: RUNS.other }), isOwn: false })
  })

  test('nothing fresh and nothing of ours: no run', () => {
    expect(pickRun(entries(), [SESSIONS.none], NOW + 48 * HOUR)).toBeNull()
    expect(pickRun([], [SESSIONS.live], NOW)).toBeNull()
  })

  test("our own run is ours at any age, and so is one an earlier id of this process started", () => {
    expect(pickRun(entries(), [SESSIONS.live], NOW + 48 * HOUR)?.entry.runId).toBe(RUNS.live)
    expect(pickRun(entries(), ['after-a-clear', SESSIONS.waiting], NOW)).toEqual({ entry: expect.objectContaining({ runId: RUNS.waiting }), isOwn: true })
    // an empty session id never matches a run recorded without one
    expect(pickRun(entries(), [''], NOW + 48 * HOUR)).toBeNull()
  })
})

describe('the arithmetic is the page\'s', () => {
  test('stage weights are the page\'s own, and every stage, status and wait the page names has a word here', () => {
    expect(STAGE_WEIGHT).toEqual(PAGE_LABELS.STAGE_WEIGHT)
    expect(Object.keys(STAGE_LABELS)).toEqual(Object.keys(PAGE_LABELS.STAGE_LABELS))
    expect(Object.keys(TASK_LABELS)).toEqual(Object.keys(PAGE_LABELS.TASK_LABELS))
    expect(Object.keys(WAIT_LABELS)).toEqual(Object.keys(PAGE_LABELS.WAIT_LABELS))
  })

  test('the words are the mod\'s own', () => {
    expect(STAGE_LABELS).toEqual({
      context: 'Контекст', interview: "Інтерв'ю", design: 'Дизайн', clarify: 'Звірка', contract: 'Контракт',
      taskmap: 'План задач', implement: 'Реалізація', review: 'Ревʼю', ship: 'Здача',
    })
    expect(TASK_LABELS).toEqual({
      pending: 'не почато', 'in-progress': 'пишеться', review: 'на ревʼю', repair: 'лагодиться', done: 'готово', failed: 'впало',
    })
    expect(WAIT_LABELS).toEqual({
      briefing: 'Відповідай у чаті на питання брифу',
      plan: 'Подивись план і скажи, чи йти далі',
      action: 'Потрібна твоя дія або дозвіл',
      stop: 'Прогін зупинився — потрібне твоє рішення',
      other: 'Потрібна твоя відповідь',
    })
  })

  test('a flow stage names and weighs itself; a bare stage takes the tables', () => {
    const diag = stateOf(RUNS.other)
    expect(diag.stages.map(st => stageLabel(st))).toEqual(['Investigate', 'Cause', 'Fix plan', 'Fix', 'Verify'])
    expect(diag.stages.map(st => stageWeight(st))).toEqual([2, 1, 1, 4, 2])
    const bare = stateOf(RUNS.live).stages.find(st => st.id === 'implement')
    if (!bare) throw new Error('the live fixture has no implement stage')
    expect(bare.label).toBeUndefined()
    expect(stageLabel(bare)).toBe('Реалізація')
    expect(stageWeight(bare)).toBe(6)
    // a file anything can write: a blank label or a non-number weight is no override
    const odd = toRunState({ stages: [{ id: 'design', status: 'active', label: '  ', weight: '9' }] })
    if (!odd) throw new Error('state not parsed')
    expect(stageLabel(odd.stages[0]!)).toBe('Дизайн')
    expect(stageWeight(odd.stages[0]!)).toBe(2)
  })

  for (const key of ['live', 'waiting', 'other', 'finished'] as const) {
    test(`progress, working time and every clock match the page: ${key}`, () => {
      const runId = RUNS[key]
      const page = PAGE[runId]
      if (!page) throw new Error(`no page numbers for ${runId}`)
      const s = stateOf(runId)
      const nowMs = runNow(s, NOW)
      const W = waitSpans(s, nowMs)
      expect(progress(s)).toBe(page.progress)
      expect(runTimes(s, NOW)).toEqual({ worked: page.workedMs, waited: page.waitedMs })
      expect(dur(s.startedAt, s.finishedAt, nowMs, W) || '—').toBe(page.runClock)
      const active = activeStage(s)
      expect(active ? active.id : null).toBe(page.activeStage)
      expect(Object.fromEntries(s.stages.map(st => [st.id, stageClock(st, nowMs, W)]))).toEqual(page.stageTimes)
      expect(Object.fromEntries(s.tasks.map(t => [t.id, unitClock(t, nowMs, W)]))).toEqual(page.taskTimes)
      expect(s.tasks.filter(t => t.status === 'done').length).toBe(page.tasksDone)
      expect(coverage(s.requirements)).toEqual(page.coverage)
      expect(isWaiting(s)).toBe(page.isWaiting)
      if (page.waitClock !== null) expect(dur(s.waiting?.since, undefined, nowMs)).toBe(page.waitClock)
    })
  }

  test('the main fixture really exercises the waits: worked time is wall time less them', () => {
    const page = PAGE[RUNS.live]
    const s = stateOf(RUNS.live)
    const wall = NOW - Date.parse(s.startedAt ?? '')
    expect(page?.waitedMs).toBe(25 * 60 * 1000)
    expect(runTimes(s, NOW).worked).toBe(wall - 25 * 60 * 1000)
  })

  test('an open wait stops the clock: an hour later the waiting run has worked no longer', () => {
    const s = stateOf(RUNS.waiting)
    expect(runTimes(s, NOW + HOUR).worked).toBe(runTimes(s, NOW).worked)
    expect(runTimes(stateOf(RUNS.live), NOW + HOUR).worked).toBe(runTimes(stateOf(RUNS.live), NOW).worked + HOUR)
  })
})

describe('what the band says', () => {
  test('stage, progress, units, wave and working time, the less important parts dropped first', () => {
    const s = stateOf(RUNS.live)
    expect(bandStats(s, NOW, 120)).toBe('Реалізація · 51% · задачі 1/5 · хвиля 1–2/3 · ⏱ 50 хв')
    expect(bandStats(s, NOW, 80)).toBe('Реалізація · 51% · задачі 1/5')
    expect(bandStats(s, NOW, 20)).toBe('Реалізація · 51%')
    // strict priority: the wave would fit here, but it never outlives the time it ranks below
    expect(bandStats(stateOf(RUNS.waiting), NOW, 88)).toBe('План задач · 41% · задачі 0/3')
    expect(bandStats(stateOf(RUNS.waiting), NOW, 120)).toBe('План задач · 41% · задачі 0/3 · хвиля 1/2 · ⏱ 1 год 05 хв')
    // a diagnose run: its own stage name, and progress on its own weights (2 of 10, half done)
    expect(bandStats(stateOf(RUNS.other), NOW, 120)).toBe('Investigate · 10% · ⏱ 25 хв')
  })

  test('the current wave is the span of running units, else the first unfinished one', () => {
    expect(waveSpan(stateOf(RUNS.live).tasks)).toEqual({ from: 1, to: 2, last: 3 })
    expect(waveSpan(stateOf(RUNS.waiting).tasks)).toEqual({ from: 1, to: 1, last: 2 })
    expect(waveSpan([])).toBeNull()
  })

  test('the wait line: the agent note, else what the kind asks', () => {
    expect(waitText({ kind: 'plan', note: 'план у чаті' })).toBe('план у чаті')
    expect(waitText({ kind: 'action' })).toBe('Потрібна твоя дія або дозвіл')
    expect(waitText({ kind: 'lunch' })).toBe('Потрібна твоя відповідь')
    expect(waitText({ kind: 'constructor' })).toBe('Потрібна твоя відповідь')
  })
})

describe('the stale badge', () => {
  test('an open run silent for more than 2 h is badged in whole hours, as on the page', () => {
    const s = stateOf(RUNS.live)
    const updated = Date.parse(s.updatedAt ?? '')
    expect(staleBadge(s, updated + HOUR)).toBeNull()
    expect(staleBadge(s, updated + 2 * HOUR)).toBeNull()
    expect(staleBadge(s, updated + 2 * HOUR + 1000)).toBe('не оновлювався 2 год')
    expect(staleBadge(s, updated + 30 * HOUR)).toBe('не оновлювався 30 год')
  })

  test('a finished run or one with no clock carries none', () => {
    const fin = stateOf(RUNS.finished)
    expect(staleBadge(fin, Date.parse(fin.updatedAt ?? '') + 48 * HOUR)).toBeNull()
    expect(staleBadge({ ...stateOf(RUNS.live), updatedAt: undefined }, NOW)).toBeNull()
  })

  test('a finished run is 100 %, as on the page, whatever its stages say', () => {
    const fin = stateOf(RUNS.finished)
    expect(progress(fin)).toBe(100)
    expect(progress({ ...fin, stages: fin.stages.map(st => ({ ...st, status: 'pending' })) })).toBe(100)
  })
})

describe('the dashboard address', () => {
  test('the port comes from serve.pid, else whoami.json', () => {
    expect(dashboardPort(FILES['serve.pid'], FILES['whoami.json'])).toBe(PORTS.servePid)
    expect(dashboardPort(undefined, FILES['whoami.json'])).toBe(PORTS.whoami)
    expect(dashboardPort('garbage', FILES['whoami.json'])).toBe(PORTS.whoami)
    expect(dashboardPort(undefined, '{"port": "x"}')).toBeNull()
    expect(dashboardPort(undefined, undefined)).toBeNull()
    expect(dashboardUrl(PORTS.servePid, RUNS.live)).toBe(`http://localhost:63100/dashboard.html?run=${RUNS.live}`)
  })
})
