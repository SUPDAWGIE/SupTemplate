// The pure half of sup-run-progress: reading the run dashboard's files, choosing the run
// to show, and the numbers the band and the pane draw. No `$` here, so the tests run it
// directly.
//
// The progress and working-time arithmetic is the dashboard page's own
// (tools/run_dashboard/dashboard.html: `progress`, `coverage`, and the DECISIONS block's
// `waitSpans`, `workedMs`, `isWaiting`), restated for the mod's typed state.
// tests/model.test.ts holds every number equal to what the page computes and draws for
// the same files, and the stage weights and status names equal to the page's tables. The
// words are the mod's own: they are Ukrainian, whatever language the page is in.
import type { RunFinding, RunRequirements, RunStage, RunState, RunUnit, RunWait, RunWaitSpan } from '../types'

// ── the page's tables, in the mod's words ─────────────────────────────────────────────────────────

export const STAGE_LABELS: Record<string, string> = {
  context: 'Контекст', interview: "Інтерв'ю", design: 'Дизайн', clarify: 'Звірка',
  contract: 'Контракт', taskmap: 'План задач', implement: 'Реалізація',
  review: 'Ревʼю', ship: 'Здача',
}
export const STAGE_WEIGHT: Record<string, number> = {
  context: 1, interview: 1, design: 2, clarify: 1, contract: 1,
  taskmap: 1, implement: 6, review: 2, ship: 1,
}
export const TASK_LABELS: Record<string, string> = {
  pending: 'не почато', 'in-progress': 'пишеться', review: 'на ревʼю',
  repair: 'лагодиться', done: 'готово', failed: 'впало',
}
export const WAIT_LABELS: Record<string, string> = {
  briefing: 'Відповідай у чаті на питання брифу',
  plan: 'Подивись план і скажи, чи йти далі',
  action: 'Потрібна твоя дія або дозвіл',
  stop: 'Прогін зупинився — потрібне твоє рішення',
  other: 'Потрібна твоя відповідь',
}

// The pane's words for a stage's status.
export const STAGE_STATUS_LABELS: Record<string, string> = {
  pending: 'попереду', active: 'іде', done: 'готово', skipped: 'пропущено', failed: 'впало',
}

/** A unit in one of these is being worked on: written, reviewed or repaired. */
export const RUNNING: readonly string[] = ['in-progress', 'review', 'repair']

export const LIVE_POLL_MS = 5000
export const IDLE_POLL_MS = 60000
/** Consecutive failed reads before the band says so; one is a write landing mid-read. */
export const FAIL_LIMIT = 3
/** An unfinished run of another session counts only while updated this recently. */
export const FRESH_MS = 24 * 3600 * 1000

// A key from a file anything can write, looked up as the table's own ("constructor" is a key too).
export const label = (table: Record<string, string>, key: string | undefined): string | undefined =>
  key !== undefined && Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined

// A non-AutoPilot flow's stage carries its own name and weight, as on the page
// (`stageLabel`, `stageWeight`); AutoPilot's and older runs' bare stages take the tables.
export const stageLabel = (st: RunStage): string => st.label || (label(STAGE_LABELS, st.id) ?? st.id)
export const stageWeight = (st: RunStage): number =>
  st.weight ?? (Object.prototype.hasOwnProperty.call(STAGE_WEIGHT, st.id) ? STAGE_WEIGHT[st.id] ?? 1 : 1)

// ── reading the files ─────────────────────────────────────────────────────────

/**
 * The JSON body of a `window.<NAME> = {...}` file, as run_state.py writes it: the prefix
 * stripped, then parsed. Throws on a body that does not parse, as a file caught mid-write
 * does; the caller keeps its last good value then.
 */
export function parseWindowJs(text: string, name: string): unknown {
  const body = text
    .replace(/^﻿/, '')
    .replace(new RegExp(`^\\s*window\\.${name}\\s*=\\s*`), '')
    .replace(/;\s*$/, '')
  return JSON.parse(body)
}

export type RegistryEntry = {
  runId: string
  title: string
  status: string
  startedAt?: string
  updatedAt?: string
  sessionId?: string
}

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null
const str = (v: unknown): string | undefined => (typeof v === 'string' ? v : undefined)
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : [])
// Counters are numbers by coercion, as the page's `num`.
const num = (v: unknown): number => {
  const n = Number(v)
  return Number.isFinite(n) ? n : 0
}
// Drops the keys left undefined: $.state holds JSON data.
const defined = <T extends Obj>(o: T): T =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined)) as T

/** A run id is a folder name under runs/; anything else is never turned into a path. */
const RUN_ID = /^[A-Za-z0-9_-]{1,128}$/

export function registryEntries(raw: unknown): RegistryEntry[] {
  const runs = isObj(raw) ? list(raw.runs) : []
  const out: RegistryEntry[] = []
  for (const r of runs) {
    if (!isObj(r) || typeof r.runId !== 'string' || !RUN_ID.test(r.runId)) continue
    out.push(defined({
      runId: r.runId,
      title: str(r.title) || str(r.slug) || r.runId,
      status: str(r.status) ?? '',
      startedAt: str(r.startedAt),
      updatedAt: str(r.updatedAt),
      sessionId: str(r.sessionId) || undefined,
    }))
  }
  return out
}

export const at = (iso: unknown): number | null => {
  if (typeof iso !== 'string') return null
  const t = Date.parse(iso)
  return Number.isNaN(t) ? null : t
}

// run_state.py's `updatedAt or startedAt`: the run's last sign of life.
const lastSeen = (e: RegistryEntry): number | null => at(e.updatedAt || e.startedAt)

const newest = (entries: readonly RegistryEntry[]): RegistryEntry | undefined =>
  [...entries].sort((a, b) =>
    (lastSeen(b) ?? -Infinity) - (lastSeen(a) ?? -Infinity) || (a.runId < b.runId ? -1 : 1))[0]

/**
 * The run to show: this session's newest unfinished run (`ownIds` is this session's id and
 * the ids it had before a /clear); else the newest unfinished run updated in the last 24 h,
 * which belongs to another session; else none.
 */
export function pickRun(
  entries: readonly RegistryEntry[],
  ownIds: readonly string[],
  nowMs: number,
): { entry: RegistryEntry; isOwn: boolean } | null {
  const open = entries.filter(e => e.status !== 'finished')
  const ids = ownIds.filter(Boolean)
  const mine = newest(open.filter(e => e.sessionId !== undefined && ids.includes(e.sessionId)))
  if (mine) return { entry: mine, isOwn: true }
  const fresh = newest(open.filter(e => {
    const seen = lastSeen(e)
    return seen !== null && nowMs - seen <= FRESH_MS
  }))
  return fresh ? { entry: fresh, isOwn: false } : null
}

/** The fields the band and the pane draw, from a parsed state.js; null when it is no object. */
export function toRunState(raw: unknown): RunState | null {
  if (!isObj(raw)) return null
  const stages: RunStage[] = list(raw.stages).filter(isObj).map(s => defined({
    id: String(s.id ?? ''),
    status: str(s.status) ?? '',
    startedAt: str(s.startedAt),
    finishedAt: str(s.finishedAt),
    note: str(s.note) || undefined,
    label: str(s.label)?.trim() || undefined,
    weight: typeof s.weight === 'number' && Number.isFinite(s.weight) && s.weight > 0 ? s.weight : undefined,
  }))
  const tasks: RunUnit[] = list(raw.tasks).filter(isObj).map(t => defined({
    id: String(t.id ?? '?'),
    title: str(t.title) ?? String(t.id ?? ''),
    // the page groups by `t.wave ?? 1`
    wave: t.wave === undefined || t.wave === null ? 1 : num(t.wave),
    zone: list(t.zone).filter(z => typeof z === 'string') as string[],
    status: str(t.status) ?? '',
    startedAt: str(t.startedAt),
    finishedAt: str(t.finishedAt),
    repairs: num(t.repairs),
    handoffs: num(t.handoffs),
  }))
  // the page waits on any object with a key in it; `{}` is a cleared wait
  const w = raw.waiting
  const waiting: RunWait | null = isObj(w) && Object.keys(w).length
    ? defined({ kind: str(w.kind), note: str(w.note) || undefined, since: str(w.since) })
    : null
  const waits: RunWaitSpan[] = list(raw.waits).filter(isObj)
    .map(x => defined({ since: str(x.since), until: str(x.until) }))
  const r = raw.requirements
  const requirements: RunRequirements | null = isObj(r)
    ? { total: num(r.total), done: num(r.done), dropped: num(r.dropped), deferred: num(r.deferred) }
    : null
  const blind = raw.blind
    ? {
        findings: list(isObj(raw.blind) ? raw.blind.findings : undefined).flatMap((f): RunFinding[] =>
          typeof f === 'string' ? [{ text: f, drift: false }]
            : isObj(f) ? [{ text: String(f.text ?? ''), drift: Boolean(f.drift) }] : []),
      }
    : null
  return defined({
    runId: str(raw.runId),
    slug: str(raw.slug),
    title: str(raw.title) ?? str(raw.slug) ?? 'прогін',
    startedAt: str(raw.startedAt),
    updatedAt: str(raw.updatedAt),
    finishedAt: str(raw.finishedAt) || undefined,
    waiting, waits, stages, tasks, requirements, blind,
  })
}

// ── clocks ────────────────────────────────────────────────────────────────────

export type Span = [number, number]

/** The page's clock face: `m:ss`, or `h:mm:ss` from an hour. */
export function clock(span: number): string {
  let s = Math.max(0, Math.round(span / 1000))
  const h = Math.floor(s / 3600)
  s -= h * 3600
  const m = Math.floor(s / 60)
  s -= m * 60
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}

/**
 * The owner's waits as [from, to] spans in ms: every closed wait in `waits`, and the open
 * one up to now (or up to the finish, for a run closed mid-wait). No working clock counts them.
 */
export function waitSpans(s: RunState, nowMs: number): Span[] {
  const spans: Span[] = []
  for (const w of s.waits) {
    const a = at(w.since), b = at(w.until)
    if (a !== null && b !== null && b > a) spans.push([a, b])
  }
  if (s.waiting) {
    const a = at(s.waiting.since), fin = at(s.finishedAt)
    const b = fin === null ? nowMs : Math.min(nowMs, fin)
    if (a !== null && b > a) spans.push([a, b])
  }
  return spans
}

/** Milliseconds of [fromMs, toMs] outside every wait; spans clipped and merged first. */
export function workedMs(fromMs: number | null, toMs: number | null, spans: readonly Span[]): number {
  if (fromMs === null || toMs === null || !(toMs > fromMs)) return 0
  const cut = spans
    .map(([a, b]): Span => [Math.max(a, fromMs), Math.min(b, toMs)])
    .filter(([a, b]) => b > a)
    .sort((x, y) => x[0] - y[0])
  let waited = 0, edge = fromMs
  for (const [a, b] of cut) {
    const lo = Math.max(a, edge)
    if (b > lo) {
      waited += b - lo
      edge = b
    }
  }
  return toMs - fromMs - waited
}

/** A finished run waits for nobody, whatever a stray `waiting` says. */
export const isWaiting = (s: RunState): boolean => s.waiting !== null && !s.finishedAt

/** The instant the run's clocks are drawn at: its finish, or now. */
export const runNow = (s: RunState, nowMs: number): number => (s.finishedAt ? at(s.finishedAt) ?? nowMs : nowMs)

/** The page's `dur`: a clock from `fromIso` to `toIso` (or now); working time when given spans. */
export function dur(fromIso: string | undefined, toIso: string | undefined, nowMs: number, spans?: readonly Span[]): string {
  const a = at(fromIso)
  if (a === null) return ''
  const b = toIso ? at(toIso) : nowMs
  if (b === null) return ''
  return clock(spans ? workedMs(a, b, spans) : b - a)
}

/** The run's working time and the time it spent waiting for the owner, as the page's Час card. */
export function runTimes(s: RunState, nowMs: number): { worked: number; waited: number } {
  const end = runNow(s, nowMs)
  const start = at(s.startedAt)
  if (start === null) return { worked: 0, waited: 0 }
  const worked = workedMs(start, end, waitSpans(s, end))
  return { worked, waited: Math.max(0, end - start - worked) }
}

export const activeStage = (s: RunState): RunStage | undefined => s.stages.find(x => x.status === 'active')

/** A stage's clock as the page's stage ribbon has it: running, finished, or nothing. */
export const stageClock = (st: RunStage, nowMs: number, spans: readonly Span[]): string =>
  st.status === 'active' ? dur(st.startedAt, undefined, nowMs, spans)
    : st.finishedAt ? dur(st.startedAt, st.finishedAt, nowMs, spans) : ''

/** A unit's clock as the page's table has it; a unit not started has none. */
export const unitClock = (t: RunUnit, nowMs: number, spans: readonly Span[]): string =>
  t.status === 'pending' ? '' : dur(t.startedAt, t.finishedAt, nowMs, spans)

// ── progress and coverage ─────────────────────────────────────────────────────

/**
 * The road travelled, weighted by how long stages take, the implement stage moving on its
 * share of finished units; any other running stage counts half. Effort, not coverage.
 */
export function progress(s: RunState): number {
  // a finished run has travelled the whole road, as on the page
  if (s.finishedAt) return 100
  const share = s.tasks.length ? s.tasks.filter(t => t.status === 'done').length / s.tasks.length : 0
  let got = 0, total = 0
  for (const st of s.stages) {
    const w = stageWeight(st)
    total += w
    if (st.status === 'done' || st.status === 'skipped') got += w
    else if (st.status === 'active') got += w * (st.id === 'implement' ? share : 0.5)
  }
  return total ? Math.round((got / total) * 100) : 0
}

/** Closed requirements against the LIVE ones: dropped and deferred rows leave the count. */
export function coverage(r: RunRequirements | null): { pct: number; done: number; live: number } | null {
  if (!r || !r.total) return null
  const live = r.total - r.dropped - r.deferred
  if (live <= 0) return null
  return { pct: Math.round((r.done / live) * 100), done: r.done, live }
}

// ── what the band says ────────────────────────────────────────────────────────

/**
 * The wave the run is in: the span of waves holding a running unit; with none running, the
 * first wave with an unfinished unit; with everything finished, the last. `last` is the
 * highest wave. Null without units.
 */
export function waveSpan(tasks: readonly RunUnit[]): { from: number; to: number; last: number } | null {
  if (!tasks.length) return null
  const last = Math.max(...tasks.map(t => t.wave))
  const running = tasks.filter(t => RUNNING.includes(t.status)).map(t => t.wave)
  if (running.length) return { from: Math.min(...running), to: Math.max(...running), last }
  const open = tasks.filter(t => t.status !== 'done' && t.status !== 'failed').map(t => t.wave)
  const wave = open.length ? Math.min(...open) : last
  return { from: wave, to: wave, last }
}

/** An open run silent this long is badged; the page's and `run_state.py check`'s 2 h. */
export const STALE_MS = 2 * 3600 * 1000

/**
 * The page's stale badge, in the mod's words: `не оновлювався N год` (whole hours) for an unfinished run whose
 * `updatedAt` is more than 2 h old; null otherwise.
 */
export function staleBadge(s: RunState, nowMs: number): string | null {
  if (s.finishedAt) return null
  const t = at(s.updatedAt)
  if (t === null || nowMs - t <= STALE_MS) return null
  return `не оновлювався ${Math.floor((nowMs - t) / 3600000)} год`
}

/** What the owner is asked: the agent's note, else the page's line for the kind. */
export const waitText = (w: RunWait): string =>
  w.note || label(WAIT_LABELS, w.kind) || WAIT_LABELS.other || ''

/** Working time in whole minutes, the band's resolution: `42 хв`, `1 год 05 хв`. */
export function minutesText(span: number): string {
  const m = Math.floor(Math.max(0, span) / 60000)
  return m < 60 ? `${m} хв` : `${Math.floor(m / 60)} год ${String(m % 60).padStart(2, '0')} хв`
}

/** Cells the band keeps for its two buttons and the shortest useful title. */
const BAND_RESERVED = 46

/**
 * The band's numbers in reading order: stage and progress always; then, as the width
 * allows, units done of total, working time and the wave, in that priority: the wave is
 * dropped first, then the time, then the units.
 */
export function bandStats(s: RunState, nowMs: number, columns: number): string {
  const st = activeStage(s)
  const head = `${st ? stageLabel(st) : 'між етапами'} · ${progress(s)}%`
  const wave = waveSpan(s.tasks)
  const optional: Array<[slot: number, text: string | null]> = [
    [0, s.tasks.length ? `задачі ${s.tasks.filter(t => t.status === 'done').length}/${s.tasks.length}` : null],
    [2, `⏱ ${minutesText(runTimes(s, nowMs).worked)}`],
    [1, wave ? `хвиля ${wave.from === wave.to ? wave.from : `${wave.from}–${wave.to}`}/${wave.last}` : null],
  ]
  const budget = columns - BAND_RESERVED
  const kept: Array<[number, string]> = []
  let length = head.length
  for (const [slot, part] of optional) {
    if (part === null) continue
    if (length + 3 + part.length > budget) break   // strict priority: nothing after a part that did not fit
    kept.push([slot, part])
    length += 3 + part.length
  }
  return [head, ...kept.sort((a, b) => a[0] - b[0]).map(([, part]) => part)].join(' · ')
}

// ── the dashboard page ────────────────────────────────────────────────────────

const port = (v: unknown): number | null => {
  const n = typeof v === 'string' ? Number(v) : v
  return typeof n === 'number' && Number.isInteger(n) && n > 0 && n < 65536 ? n : null
}

/** The server's port: serve.pid (`<port> <pid>`) first, whoami.json's `port` second. */
export function dashboardPort(servePid?: string, whoami?: string): number | null {
  const fromPid = servePid === undefined ? null : port(servePid.trim().split(/\s+/)[0])
  if (fromPid !== null) return fromPid
  if (whoami === undefined) return null
  try {
    const who: unknown = JSON.parse(whoami.replace(/^﻿/, ''))
    return isObj(who) && typeof who.port === 'number' ? port(who.port) : null
  } catch {
    return null
  }
}

export const dashboardUrl = (p: number, runId: string): string =>
  `http://localhost:${p}/dashboard.html?run=${encodeURIComponent(runId)}`

/** The page's `ago`, for the pane's "updated" line. */
export function ago(iso: string | undefined, nowMs: number): string {
  const t = at(iso)
  if (t === null) return '—'
  const s = Math.max(0, Math.round((nowMs - t) / 1000))
  if (s < 60) return `${s} с тому`
  const m = Math.floor(s / 60)
  return m < 60 ? `${m} хв тому` : `${Math.floor(m / 60)} год тому`
}
