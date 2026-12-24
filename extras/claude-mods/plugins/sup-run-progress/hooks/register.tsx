// sup-run-progress: the live autopilot run on a band above the prompt, and a pane with its
// stages and units. It reads production/run-dashboard/ (registry.js and the run's
// state.js, both written by tools/run_dashboard/run_state.py) and never writes there; the
// only processes it runs are behind Дашборд: the dashboard's own server, and the browser opener.
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { RunState, RunUnit, RunView } from '../types'
import {
  FAIL_LIMIT,
  IDLE_POLL_MS,
  LIVE_POLL_MS,
  STAGE_STATUS_LABELS,
  TASK_LABELS,
  WAIT_LABELS,
  activeStage,
  ago,
  bandStats,
  clock,
  coverage,
  dashboardPort,
  dashboardUrl,
  dur,
  isWaiting,
  label,
  parseWindowJs,
  pickRun,
  progress,
  registryEntries,
  runNow,
  runTimes,
  staleBadge,
  stageClock,
  stageLabel,
  toRunState,
  unitClock,
  waitSpans,
  waitText,
} from './model'
import type { RegistryEntry } from './model'

type Engine = EngineInterface

const PANE = 'sup-run-progress'
const PANE_TITLE = 'Прогін'
const EMPTY: RunView = { pick: null, now: 0, error: null }

const view = atom({ plugin: 'sup-run-progress', key: 'view' } as const, EMPTY)
const isHidden = atom({ plugin: 'sup-run-progress', key: 'isHidden' } as const, false)
const ownIds = atom({ plugin: 'sup-run-progress', key: 'ownIds' } as const, [] as string[])

const OTHER_SESSION = 'інша сесія'
const NO_SERVER = 'Сервер дашборду не запущено: python tools/run_dashboard/run_state.py serve'
const SHOW_ARGS = new Set(['show', 'on', 'показати'])
const HIDE_ARGS = new Set(['hide', 'off', 'сховати'])

// Marks and theme colours for a status read from a file anything can write.
type Mark = readonly [glyph: string, color?: string]
const STAGE_MARK: Record<string, Mark> = {
  done: ['✓', 'success'], skipped: ['–'], active: ['●', 'suggestion'], failed: ['✗', 'error'], pending: ['○'],
}
const UNIT_MARK: Record<string, Mark> = {
  done: ['✓', 'success'], 'in-progress': ['●', 'warning'], review: ['◇', 'suggestion'],
  repair: ['↺', 'warning'], failed: ['✗', 'error'], pending: ['○'],
}
const markOf = (table: Record<string, Mark>, status: string): Mark =>
  Object.prototype.hasOwnProperty.call(table, status) ? table[status] ?? ['○'] : ['○']
const tone = (color?: string) => (color ? { color } : {})

// ── polling ─────────────────────────────────────────────────────────────────
// What the module remembers between polls. A reload starts it over, and the first poll
// after one takes the last good state from $.state, which the host keeps.

type Memory = {
  entries: RegistryEntry[] | null
  regFails: number
  runId: string | null
  state: RunState | null
  stateFails: number
}
const mem: Memory = { entries: null, regFails: 0, runId: null, state: null, stateFails: 0 }
let lastPollAt = -Infinity
let isPolling = false
let isLive = false
let ticker: { cancel: () => void } | undefined

async function dashboardDir($: Engine): Promise<string> {
  const root = await $.session.root()
  return `${root.replace(/[\\/]+$/, '')}/production/run-dashboard`
}

type Read = { ok: true; value: unknown } | { ok: false; isMissing: boolean }

// A file that is there but does not read or parse is a write in flight, not a missing run.
async function readWindowJs($: Engine, path: string, name: string): Promise<Read> {
  let text: unknown
  try {
    text = await $.fs.read(path)
  } catch {
    const exists = await $.fs.exists(path).catch(() => true)
    return { ok: false, isMissing: !exists }
  }
  try {
    if (typeof text !== 'string') return { ok: false, isMissing: false }
    return { ok: true, value: parseWindowJs(text, name) }
  } catch {
    return { ok: false, isMissing: false }
  }
}

async function sessionIds($: Engine): Promise<string[]> {
  const id = await $.session.id().catch(() => '')
  return [id, ...(await read($, ownIds))].filter(Boolean)
}

async function show($: Engine, next: RunView): Promise<void> {
  const shown = await read($, view)
  // nothing on show before or after: no write, so no redraw for a minute that changed nothing
  if (!shown.pick && !next.pick && shown.error === next.error) return
  const value = JSON.parse(JSON.stringify(next)) as RunView
  await update($, view, () => value)
}

async function poll($: Engine): Promise<void> {
  if (isPolling) return
  isPolling = true
  try {
    const now = await $.clock.now()
    lastPollAt = now
    const dir = await dashboardDir($)

    const reg = await readWindowJs($, `${dir}/registry.js`, 'REGISTRY')
    if (reg.ok) {
      mem.entries = registryEntries(reg.value)
      mem.regFails = 0
    } else if (reg.isMissing) {
      mem.entries = []
      mem.regFails = 0
    } else {
      mem.regFails += 1
    }

    const picked = mem.entries ? pickRun(mem.entries, await sessionIds($), now) : null
    if (!picked) {
      Object.assign(mem, { runId: null, state: null, stateFails: 0 })
      isLive = false
      const error = mem.entries === null && mem.regFails >= FAIL_LIMIT ? 'registry.js прогонів не читається' : null
      await show($, { pick: null, now, error })
      return
    }

    const { entry, isOwn } = picked
    if (mem.runId !== entry.runId) {
      const kept = (await read($, view)).pick
      Object.assign(mem, { runId: entry.runId, stateFails: 0, state: kept?.runId === entry.runId ? kept.state : null })
    }
    let error: string | null = null
    const st = await readWindowJs($, `${dir}/runs/${entry.runId}/state.js`, 'STATE')
    const state = st.ok ? toRunState(st.value) : null
    if (state && state.runId === entry.runId) {
      mem.state = state
      mem.stateFails = 0
    } else if (state) {
      // the page's identity check: another run's numbers under this run's name are worse than none
      mem.state = null
      error = 'state.js належить іншому прогону, дані не показано'
    } else {
      mem.stateFails += 1
      if (mem.stateFails >= FAIL_LIMIT) error = 'стан прогону не читається'
    }
    isLive = !mem.state?.finishedAt
    await show($, { pick: { runId: entry.runId, title: entry.title, isOwn, state: mem.state }, now, error })
  } catch {
    // a failed poll draws what the last good one drew; the next tick tries again
  } finally {
    isPolling = false
  }
}

// One tick every 5 s; a poll is due after 5 s while a run is live, after 60 s otherwise.
async function tick($: Engine): Promise<void> {
  if (isPolling) return
  try {
    const now = await $.clock.now()
    if (now - lastPollAt >= (isLive ? LIVE_POLL_MS : IDLE_POLL_MS)) await poll($)
  } catch {
    // the next tick tries again
  }
}

// ── the two buttons ─────────────────────────────────────────────────────────

async function openPane($: Engine): Promise<void> {
  try {
    const placed = await $.ui.open({ id: PANE, title: PANE_TITLE })
    if (!placed.isPlaced) $.ui.toast(`Панель прогону відкрито, але не показано: ${placed.reason}`)
  } catch {
    $.ui.toast('Не вдалося відкрити панель прогону')
  }
}

// `run_state.py serve` reuses a live server or starts one (it outlives the call), and prints the URL.
// Nothing else starts it after a reboot, so the button does; the files are the fallback.
async function servePort($: Engine): Promise<number | null> {
  try {
    const root = (await $.session.root()).replace(/[\\/]+$/, '')
    const ran = await $.process.run(['python', 'tools/run_dashboard/run_state.py', 'serve'], { cwd: root, timeoutMs: 20000 })
    if (ran.exitCode !== 0) return null
    const found = /http:\/\/localhost:(\d{2,5})\//.exec(ran.stdout)
    return found ? Number(found[1]) : null
  } catch {
    return null
  }
}

// The desktop app draws a Link to http://localhost as plain text (a remote surface follows
// https only), so the page is opened by the OS's URL handler, as a click on a link would be.
async function openDashboard($: Engine, runId: string): Promise<void> {
  try {
    const dir = await dashboardDir($)
    const text = async (name: string): Promise<string | undefined> => {
      try {
        const got = await $.fs.read(`${dir}/${name}`)
        return typeof got === 'string' ? got : undefined
      } catch {
        return undefined
      }
    }
    const port =
      (await servePort($)) ?? dashboardPort(await text('serve.pid')) ?? dashboardPort(undefined, await text('whoami.json'))
    if (port === null) {
      $.ui.toast(NO_SERVER)
      return
    }
    const url = dashboardUrl(port, runId)
    const ran = await $.process.run(['rundll32', 'url.dll,FileProtocolHandler', url], { timeoutMs: 15000 })
      .catch(() => null)
    if (!ran || ran.exitCode !== 0) $.ui.toast(`Не вдалося відкрити дашборд: ${url}`)
  } catch {
    $.ui.toast('Не вдалося відкрити дашборд')
  }
}

// ── hooks ───────────────────────────────────────────────────────────────────

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    try {
      await $.command.register({
        name: 'sup-run-progress',
        description: 'Смуга прогону над полем вводу: показати або сховати',
        argumentHint: '[show|hide]',
        immediate: true,
      })
    } catch {
      // the band works without its command
    }
    ticker?.cancel()
    ticker = $.clock.every(LIVE_POLL_MS, () => {
      void tick($)
    })
    await poll($)
    return next(e)
  })

  // A /clear gives the process a new session id; the run the old one started is still ours.
  on('session.end', async ($, e, next) => {
    if (e.reason === 'clear' && e.sessionId) {
      await update($, ownIds, ids => [...ids.filter(id => id !== e.sessionId), e.sessionId].slice(-16))
        .catch(() => undefined)
    }
    return next(e)
  })

  on('command.run', { command: 'sup-run-progress' }, async ($, e) => {
    const arg = e.args.trim().toLowerCase()
    if (arg && !SHOW_ARGS.has(arg) && !HIDE_ARGS.has(arg)) {
      return { text: 'Використання: /sup-run-progress [show|hide]. Без аргументу перемикає смугу прогону над полем вводу.' }
    }
    let hide = false
    await update($, isHidden, was => (hide = arg ? HIDE_ARGS.has(arg) : !was))
    if (hide) return { text: 'Смугу прогону сховано. /sup-run-progress поверне її.' }
    await poll($)
    const { pick } = await read($, view)
    if (!pick || pick.state?.finishedAt) {
      return { text: "Смугу прогону увімкнено. Живого прогону зараз немає: смуга з'явиться, щойно він почнеться." }
    }
    return { text: `Смугу прогону показано: «${pick.title}»${pick.isOwn ? '' : ` (${OTHER_SESSION})`}.` }
  }).catch(() => ({ text: 'Не вдалося перемкнути смугу прогону; спробуй /sup-run-progress ще раз.' }))

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const below = await next(e)
    if (e.props.hasSurvey || (await read($, isHidden))) return below
    const v = await read($, view)
    const pick = v.pick
    const s = pick?.state ?? null
    if (s?.finishedAt || (!s && !v.error)) return below
    const waiting = s && isWaiting(s) ? s.waiting : null
    const stale = s ? staleBadge(s, v.now) : null
    // the badge takes its cells out of the stats' budget, so the buttons still fit
    const statsColumns = e.props.bodyColumns - (stale ? stale.length + 1 : 0)
    const { Box, Text, Button } = $.ui.resolve(e)
    return (
      <Box flexDirection="column">
        {pick ? (
          <Box key="band-row" flexDirection="row" gap={1}>
            <Box key="band-title" flexShrink={1} minWidth={0}>
              <Text bold wrap="truncate-end">{pick.title}</Text>
            </Box>
            {pick.isOwn ? null : (
              <Box key="band-other" flexShrink={0}>
                <Text dimColor>{OTHER_SESSION}</Text>
              </Box>
            )}
            {s ? (
              <Box key="band-stats" flexShrink={0}>
                <Text>{bandStats(s, v.now, statsColumns)}</Text>
              </Box>
            ) : null}
            {stale ? (
              <Box key="band-stale" flexShrink={0}>
                <Text color="warning">{stale}</Text>
              </Box>
            ) : null}
            <Box key="band-buttons" flexShrink={0} flexDirection="row" gap={1}>
              <Button key="panel" label="Панель" onPress={() => void openPane($)} />
              <Button key="dashboard" label="Дашборд" onPress={() => void openDashboard($, pick.runId)} />
            </Box>
          </Box>
        ) : null}
        {waiting ? (
          <Box key="band-wait">
            <Text color="merged" bold wrap="truncate-end">{`⏸ чекає на тебе: ${waitText(waiting)}`}</Text>
          </Box>
        ) : null}
        {v.error ? (
          <Box key="band-error">
            <Text color="warning" wrap="truncate-end">{`⚠ ${v.error}`}</Text>
          </Box>
        ) : null}
        {below}
      </Box>
    )
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const v = await read($, view)
    const pick = v.pick
    const s = pick?.state ?? null
    if (!pick || !s || s.finishedAt) {
      return (
        <Box key="pane-empty" flexDirection="column">
          <Text>Живого прогону зараз немає.</Text>
          <Text dimColor>Панель оживе сама, щойно прогін почнеться (production/run-dashboard/).</Text>
          {v.error ? <Text color="warning">{`⚠ ${v.error}`}</Text> : null}
        </Box>
      )
    }

    const nowMs = runNow(s, v.now)
    const W = waitSpans(s, nowMs)
    const times = runTimes(s, v.now)
    const active = activeStage(s)
    const doneCount = s.stages.filter(x => x.status === 'done' || x.status === 'skipped').length
    const cov = coverage(s.requirements)
    const waiting = isWaiting(s) ? s.waiting : null
    const where = active
      ? `${stageLabel(active)} (${doneCount + 1} з ${s.stages.length})`
      : `між етапами (${doneCount} з ${s.stages.length})`
    const summary = [
      waiting ? '● чекає на тебе' : 'іде',
      where,
      `${progress(s)}%`,
      `⏱ ${dur(s.startedAt, s.finishedAt, nowMs, W) || '—'}`,
      waiting ? 'на паузі, поки ти не відповіси'
        : times.waited >= 1000 ? `без чекання на тебе (${clock(times.waited)})` : '',
    ].filter(Boolean).join(' · ')
    const waves = [...new Set(s.tasks.map(t => t.wave))].sort((a, b) => a - b)

    const unitRow = (t: RunUnit) => {
      const [glyph, color] = markOf(UNIT_MARK, t.status)
      const time = unitClock(t, nowMs, W)
      const hasSecondLine = t.zone.length > 0 || t.repairs > 0 || t.handoffs > 0
      return (
        <Box key={`unit-${t.id}`} flexDirection="column" paddingLeft={1}>
          <Box flexDirection="row" gap={1}>
            <Text {...tone(color)}>{glyph}</Text>
            <Box flexGrow={1} flexShrink={1} minWidth={0}>
              <Text wrap="truncate-end">{`${t.id} ${t.title}`}</Text>
            </Box>
            <Text {...tone(color)}>{label(TASK_LABELS, t.status) ?? t.status}</Text>
            {time ? <Text>{time}</Text> : null}
          </Box>
          {hasSecondLine ? (
            <Box flexDirection="row" gap={1} paddingLeft={2}>
              {t.zone.length ? (
                <Box flexShrink={1} minWidth={0}>
                  <Text dimColor wrap="truncate-end">{t.zone.join(' · ')}</Text>
                </Box>
              ) : null}
              {t.repairs ? <Text color="warning">{`ремонтів ${t.repairs}`}</Text> : null}
              {t.handoffs ? <Text dimColor>{`передач ${t.handoffs}`}</Text> : null}
            </Box>
          ) : null}
        </Box>
      )
    }

    return (
      <Box flexDirection="column">
        <Box key="pane-head" flexDirection="row" gap={1}>
          <Box flexShrink={1} minWidth={0}>
            <Text bold wrap="truncate-end">{pick.title}</Text>
          </Box>
          {pick.isOwn ? null : <Text dimColor>{OTHER_SESSION}</Text>}
        </Box>
        <Box key="pane-summary">
          <Text wrap="wrap" {...tone(waiting ? 'merged' : undefined)}>{summary}</Text>
        </Box>
        {v.error ? (
          <Box key="pane-error">
            <Text color="warning">{`⚠ ${v.error}`}</Text>
          </Box>
        ) : null}
        {waiting ? (
          <Box key="pane-wait" flexDirection="column" marginTop={1}>
            <Text color="merged" bold>{`⏸ Чекає на тебе · ${dur(waiting.since, undefined, nowMs) || '—'}`}</Text>
            <Text bold>{label(WAIT_LABELS, waiting.kind) ?? WAIT_LABELS.other ?? ''}</Text>
            {waiting.note ? <Text wrap="wrap">{waiting.note}</Text> : null}
            <Text dimColor>Відповідь у чаті, далі прогін піде сам. Поки чекаємо, годинник прогону стоїть.</Text>
          </Box>
        ) : null}

        <Box key="pane-coverage" flexDirection="row" gap={1} marginTop={1}>
          <Text bold>Покриття задачі</Text>
          <Text>{cov ? `${cov.pct}% · ${cov.done} з ${cov.live} вимог закрито` : '— · маніфест ще не заповнено'}</Text>
        </Box>

        <Box key="pane-stages" flexDirection="column" marginTop={1}>
          <Text bold>Етапи</Text>
          {s.stages.map(st => {
            const [glyph, color] = markOf(STAGE_MARK, st.status)
            const time = stageClock(st, nowMs, W)
            return (
              <Box key={`stage-${st.id}`} flexDirection="column">
                <Box flexDirection="row" gap={1}>
                  <Text {...tone(color)}>{glyph}</Text>
                  <Box flexGrow={1} flexShrink={1} minWidth={0}>
                    <Text bold={st.status === 'active'} dimColor={st.status === 'pending'} wrap="truncate-end">
                      {stageLabel(st)}
                    </Text>
                  </Box>
                  <Text dimColor>{label(STAGE_STATUS_LABELS, st.status) ?? st.status}</Text>
                  {time ? <Text>{time}</Text> : null}
                </Box>
                {st.note ? (
                  <Box paddingLeft={2}>
                    <Text dimColor wrap="truncate-end">{st.note}</Text>
                  </Box>
                ) : null}
              </Box>
            )
          })}
        </Box>

        <Box key="pane-units" flexDirection="column" marginTop={1}>
          <Text bold>Хід роботи</Text>
          {s.tasks.length ? null : (
            <Text dimColor>Задач нема: план ще не нарізаний, або розмір прогону його не вимагає.</Text>
          )}
          {waves.map(w => {
            const inWave = s.tasks.filter(t => t.wave === w)
            return (
              <Box key={`wave-${w}`} flexDirection="column">
                <Text dimColor>{`Хвиля ${w}${inWave.length > 1 ? ` — ${inWave.length} паралельно` : ''}`}</Text>
                {inWave.map(unitRow)}
              </Box>
            )
          })}
        </Box>

        {s.blind ? (
          <Box key="pane-blind" flexDirection="column" marginTop={1}>
            <Text bold>Сліпе приймання: звірка з твоїми словами</Text>
            {s.blind.findings.length ? (
              s.blind.findings.map((f, i) => (
                <Box key={`blind-${i}`} flexDirection="row" gap={1}>
                  <Text {...tone(f.drift ? 'error' : undefined)}>•</Text>
                  <Box flexShrink={1} minWidth={0}>
                    <Text wrap="wrap" {...tone(f.drift ? 'error' : undefined)}>{f.text}</Text>
                  </Box>
                </Box>
              ))
            ) : (
              <Text dimColor>Розбіжностей нема: сліпа перевірка збіглася з маніфестом.</Text>
            )}
          </Box>
        ) : null}

        <Box key="pane-foot" flexDirection="row" gap={1} marginTop={1}>
          <Box flexShrink={1} minWidth={0}>
            <Text dimColor wrap="truncate-end">{`оновлено ${ago(s.updatedAt, v.now)} · ${pick.runId}`}</Text>
          </Box>
          <Button key="pane-dashboard" label="Дашборд" onPress={() => void openDashboard($, pick.runId)} />
        </Box>
      </Box>
    )
  }).catch(($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text color="warning">⚠ Панель прогону не намалювалась; дані на сторінці «Дашборд».</Text>
  })
}
