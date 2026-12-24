// The sup-handoff mod's decisions, kept free of `$` so the tests call them directly: when to ask,
// how the threshold moves, how long a handoff may wait, whether the marker /sup-handoff wrote can
// be taken, what the fresh context is told, the handoff target (a new session or a cleared context)
// and the failure reports. Owner-facing words are Ukrainian; everything the model reads is English.

export const DEFAULT_ASK_AT = 40
export const REASK_STEP = 10
// The handoff turn gets 15 minutes from its own start to write the marker.
export const WAIT_MS = 15 * 60_000
// A handoff queued behind a long turn waits up to an hour for its turn to start.
export const START_WAIT_MS = 60 * 60_000
// A file system may round a modification time down; a marker this close to the start is fresh.
export const MTIME_SLACK_MS = 1_000
// A failure toast stays this long; the same text is also kept in the transcript.
export const FAILURE_TOAST_MS = 30_000
export const MARKER_DIR = 'production/session-state/handoff'
export const HAND_OFF = 'Передати'
export const NOT_NOW = 'Не зараз'
export const QUESTION_HEADER = 'Контекст'

/** A handoff under way, kept in `$.store` so a session that sleeps or restarts resumes it. */
export type Pending = {
  /** The session that writes the handoff. */
  oldSessionId: string
  /** Repo-relative marker path /sup-handoff writes the handoff's path into. */
  markerPath: string
  /** When the handoff began, in `$.clock.now()` milliseconds; the marker must not be older. */
  startedAt: number
  /** The main-loop turn that runs /sup-handoff, once seen. */
  writeTurnId: string | null
  /** When that turn started; the 15-minute wait counts from here. */
  writeStartedAt?: number
  /** writing: waiting for the marker; clearing: marker taken, /clear next; submitting: resume line next. */
  phase: 'writing' | 'clearing' | 'submitting'
  /** Repo-relative path of the handoff, read from the marker. */
  handoffPath?: string
  /** The owner's words after /sup-handoff-now, added to the fresh context's first message. */
  note?: string
  /**
   * A session-target handoff that clears the context after all: why the new session did not start
   * (the marker's `new-session: none (...)` line, or no such line). Reported with the resume line.
   */
  fallbackReason?: string
  /**
   * The owner cancelled a session-target handoff while its turn ran. The turn may have started the
   * new session before it saw the cancel file, so its marker is still read at the turn's end; the
   * mod never clears or resumes for it.
   */
  cancelled?: boolean
}

/** What the mod keeps per session id in `$.store`. */
export type SessionMark = {
  /** The threshold now in force; Не зараз raises it. */
  askAt: number
  /** The configured threshold the mark was made under; a changed option starts over. */
  base: number
  /** False until a measure below the threshold: stale figures after /clear must not ask. */
  isArmed: boolean
  pending: Pending | null
  /** Last write, for pruning. */
  at: number
}

export type MeasureState = {
  askAt: number
  isArmed: boolean
  isAsking: boolean
  hasPending: boolean
  hasSurface: boolean
}

/** What was found on disk for a pending handoff; an absent mtime means the file is missing. */
export type MarkerFacts = {
  markerMtimeMs?: number
  markerText?: string
  targetMtimeMs?: number
}

export type MarkerVerdict =
  | { kind: 'ready'; path: string }
  | { kind: 'missing' }
  | { kind: 'stale' }
  | { kind: 'empty' }
  | { kind: 'bad-path'; text: string }
  | { kind: 'target-missing'; path: string }
  | { kind: 'target-stale'; path: string }

/** Which wait ran out: the handoff turn never started, or it started and wrote no marker in time. */
export type Lateness = 'start' | 'turn' | null

/** The `askAtPercent` option as a threshold: 40 when unset or not a number, 0 (off) to 100. */
export function configuredAskAt(value: unknown): number {
  const n = typeof value === 'number' ? value : typeof value === 'string' && value.trim() !== '' ? Number(value) : NaN
  if (!Number.isFinite(n)) return DEFAULT_ASK_AT
  return Math.min(100, Math.max(0, n))
}

export const SESSION_MARKER_SUFFIX = '.session.path'

/**
 * The marker the handoff turn writes. The skill gets one argument, this path, so the target rides in
 * its name: `<id>.session.path` asks for a new session, `<id>.path` (the clear target) for a cleared
 * context.
 */
export function markerPathFor(sessionId: string, target: HandoffTarget = 'clear'): string {
  return target === 'session' ? `${MARKER_DIR}/${sessionId}${SESSION_MARKER_SUFFIX}` : `${MARKER_DIR}/${sessionId}.path`
}

/** Whether a marker path asks the skill to continue in a new session. */
export function isSessionMarker(markerPath: string): boolean {
  return markerPath.endsWith(SESSION_MARKER_SUFFIX)
}

/**
 * The owner's /sup-handoff-now note for a session-target handoff: the skill reads it from this file
 * and puts it into the new session's prompt (its one argument is the marker path, so the note
 * cannot ride along).
 */
export function noteFileFor(sessionId: string): string {
  return `${MARKER_DIR}/${sessionId}.note.txt`
}

/**
 * Written by /sup-handoff-now cancel during a session-target handoff: the handoff turn checks it
 * right before it starts the new session and, finding it, starts none (`new-session: none (cancelled)`).
 */
export function cancelFileFor(sessionId: string): string {
  return `${MARKER_DIR}/${sessionId}.cancel`
}

/** The answer to /sup-handoff-now cancel during a session-target handoff. */
export const CANCELLED_SESSION_TEXT =
  'sup-handoff: передачу скасовано: якщо сесію ще не запущено, її не запустять, і робота лишиться тут. ' +
  'Чи її вже запущено, я скажу, коли хід передачі закінчиться.'

/** At the end of a cancelled session handoff's turn: the cancel came after the new session started. */
export function cancelledStartedText(newSessionId: string, handoffPath: string): string {
  return (
    `sup-handoff: скасування запізнилося: нову сесію ${newSessionId} вже запущено, і робота продовжується там. ` +
    `Документ передачі: ${handoffPath}. Ця сесія лишається як є, для читання.`
  )
}

/** At the end of a cancelled session handoff's turn: no new session was started. */
export function cancelledStayText(handoffPath: string): string {
  return `sup-handoff: передачу скасовано до запуску нової сесії; робота лишається тут. Документ передачі: ${handoffPath}`
}

/** The answer to /sup-handoff-now while a cancelled session handoff's turn still runs. */
export const CANCELLED_STILL_RUNNING_TEXT =
  'sup-handoff: скасована передача ще завершує свій хід; нову передачу можна почати після нього.'

const WHERE: Record<HandoffTarget, string> = { session: 'нову сесію', clear: 'чистий контекст' }

export function questionText(percent: number, target: HandoffTarget = 'clear'): string {
  return `Контекст ${Math.round(percent)}%. Передати роботу в ${WHERE[target]}?`
}

/**
 * One context measure against the threshold. A figure below it re-arms the question (unless a
 * handoff is pending); a figure at or above it asks only when armed, idle, not already asking,
 * and someone can see the question.
 */
export function decideMeasure(state: MeasureState, percent: number | undefined): { isArmed: boolean; shouldAsk: boolean } {
  if (percent === undefined || !Number.isFinite(percent) || state.askAt <= 0) {
    return { isArmed: state.isArmed, shouldAsk: false }
  }
  if (percent < state.askAt) {
    return { isArmed: state.hasPending ? state.isArmed : true, shouldAsk: false }
  }
  const shouldAsk = state.isArmed && !state.isAsking && !state.hasPending && state.hasSurface
  return { isArmed: state.isArmed, shouldAsk }
}

/** After Не зараз the question comes back 10 points above the percent it was asked at. */
export function askAtAfterNotNow(percent: number): number {
  return Math.round(percent) + REASK_STEP
}

/** When a pending handoff stops waiting: 15 minutes after its turn started, or an hour after it began. */
export function waitDeadline(p: Pending): number {
  return p.writeStartedAt === undefined ? p.startedAt + START_WAIT_MS : p.writeStartedAt + WAIT_MS
}

export function lateness(p: Pending, now: number): Lateness {
  if (now < waitDeadline(p)) return null
  return p.writeStartedAt === undefined ? 'start' : 'turn'
}

function isPending(value: unknown): value is Pending {
  const p = value as Pending | null
  return (
    typeof p === 'object' &&
    p !== null &&
    typeof p.oldSessionId === 'string' &&
    typeof p.markerPath === 'string' &&
    typeof p.startedAt === 'number' &&
    (p.writeTurnId === null || typeof p.writeTurnId === 'string') &&
    (p.writeStartedAt === undefined || typeof p.writeStartedAt === 'number') &&
    (p.note === undefined || typeof p.note === 'string') &&
    (p.fallbackReason === undefined || typeof p.fallbackReason === 'string') &&
    (p.cancelled === undefined || typeof p.cancelled === 'boolean') &&
    (p.phase === 'writing' || p.phase === 'clearing' || p.phase === 'submitting')
  )
}

/** The record `save()` writes, built in one place so the loader and the writer cannot drift. */
export function buildMark(fields: SessionMark): SessionMark {
  return { askAt: fields.askAt, base: fields.base, isArmed: fields.isArmed, pending: fields.pending, at: fields.at }
}

/** A stored record as the mod reads it back, or undefined when it is not one. */
export function readMark(value: unknown): SessionMark | undefined {
  const m = value as SessionMark | null
  const isMark =
    typeof m === 'object' &&
    m !== null &&
    typeof m.askAt === 'number' &&
    typeof m.base === 'number' &&
    typeof m.isArmed === 'boolean' &&
    typeof m.at === 'number' &&
    (m.pending === null || isPending(m.pending))
  return isMark ? m : undefined
}

const slashes = (path: string): string => path.replace(/\\/g, '/')

/**
 * The repo-relative path a marker names: its first non-empty line, quotes, backticks, a BOM and
 * `./` stripped, backslashes turned to slashes; an absolute path is accepted under `root`. Undefined
 * for an empty marker, a path outside the repository, a `..` step or a control character.
 */
export function parseMarkerText(text: string, root: string): string | undefined {
  const line = text
    .replace(/^﻿/, '')
    .split(/\r?\n/)
    .map(part => part.trim())
    .find(part => part !== '')
  if (line === undefined) return undefined
  let path = slashes(line.replace(/^["'`]+|["'`]+$/g, '').trim())
  if (path === '' || path.length > 400 || /[\u0000-\u001f]/.test(path)) return undefined
  const isAbsolute = /^[A-Za-z]:\//.test(path) || path.startsWith('/')
  if (isAbsolute) {
    const base = slashes(root).replace(/\/+$/, '') + '/'
    if (!path.toLowerCase().startsWith(base.toLowerCase())) return undefined
    path = path.slice(base.length)
  }
  path = path.replace(/^(\.\/)+/, '')
  const parts = path.split('/')
  if (path === '' || parts.some(part => part === '..' || part === '')) return undefined
  return path
}

/**
 * Whether a pending handoff's marker can be taken: it exists, is not older than the start, names a
 * path inside the repository, and that file exists and was written during the handoff.
 */
export function judgeMarker(facts: MarkerFacts, startedAt: number, root: string): MarkerVerdict {
  if (facts.markerMtimeMs === undefined) return { kind: 'missing' }
  const since = startedAt - MTIME_SLACK_MS
  if (facts.markerMtimeMs < since) return { kind: 'stale' }
  const text = facts.markerText ?? ''
  if (text.trim() === '') return { kind: 'empty' }
  const path = parseMarkerText(text, root)
  if (path === undefined) return { kind: 'bad-path', text: text.trim().slice(0, 120) }
  if (facts.targetMtimeMs === undefined) return { kind: 'target-missing', path }
  if (facts.targetMtimeMs < since) return { kind: 'target-stale', path }
  return { kind: 'ready', path }
}

/**
 * What the fresh context is told: read the handoff and go on. The owner's note from /sup-handoff-now
 * comes last, after the handoff is read; it may hold a slash command, and the line before it keeps
 * the text from starting with `/`.
 */
export function resumeText(path: string, note?: string): string {
  const lines = [`Read ${path} and continue the work.`]
  const words = note?.trim() ?? ''
  if (words !== '') lines.push(`${NOTE_LINE}${words}`)
  return lines.join('\n')
}

const NOTE_LINE = "The owner's note, sent with /sup-handoff-now: "

/** The answer to /sup-handoff-now when it starts a handoff. */
export function startedText(hasNote: boolean, target: HandoffTarget = 'clear'): string {
  if (target === 'session') {
    return hasNote
      ? 'Claude пише передачу через /sup-handoff і запускає нову сесію; ваша нотатка буде в її першому повідомленні. Ця сесія лишиться для читання.'
      : 'Claude пише передачу через /sup-handoff і запускає нову сесію, де робота продовжиться. Ця сесія лишиться для читання.'
  }
  return hasNote
    ? 'Claude пише передачу через /sup-handoff; після цього мод очистить контекст, і чистий контекст першим повідомленням отримає вашу нотатку.'
    : 'Claude пише передачу через /sup-handoff; після цього мод очистить контекст і продовжить роботу в чистому контексті.'
}

/** The answer to /sup-handoff-now with a note while a handoff is already under way. */
export const NOTE_JOINING_TEXT = 'sup-handoff: додаю нотатку до передачі, що вже триває.'

/**
 * The same, once the handoff turn of a session-target handoff has started: that turn may already have
 * built the new session's prompt.
 */
export const NOTE_LATE_FOR_SESSION_TEXT =
  'sup-handoff: додаю нотатку, але хід передачі вже почався: якщо її не буде в першому повідомленні нової сесії, надішліть її туди самі.'

/** The report when a note came after the fresh context's first message had gone out. */
export function noteTooLateText(note: string): string {
  return `sup-handoff: перше повідомлення чистого контексту вже надіслано, тож нотатка туди не потрапила. Надішліть її окремим повідомленням: ${note}`
}

/**
 * The prompt that asks Claude to run the skill where it is not a listed slash command. A plugin's
 * `$.prompt.submit` refuses a text that begins with `/`, so the slash line itself cannot be typed.
 */
export function skillRequestText(markerPath: string): string {
  const where = isSessionMarker(markerPath) ? 'a new session' : 'a fresh context'
  return `Use the sup-handoff skill now with the argument ${markerPath}: the sup-handoff mod is handing this work to ${where}.`
}

/** The report for a handoff cancelled while waiting for the marker; the context was not cleared. */
export function cancelText(verdict: MarkerVerdict, late: Lateness, markerPath: string): string {
  const lateNote = late === 'turn' ? ' (минуло 15 хвилин від початку ходу)' : late === 'start' ? ' (хід не почався за 60 хвилин)' : ''
  let what: string
  let doc: string | undefined
  switch (verdict.kind) {
    case 'missing':
      what =
        late === 'start'
          ? 'хід /sup-handoff не почався за 60 хвилин'
          : late === 'turn'
            ? 'маркер не з’явився за 15 хвилин від початку ходу /sup-handoff'
            : 'хід /sup-handoff завершився без маркера'
      break
    case 'stale':
      what = `маркер старіший за початок передачі${lateNote}`
      break
    case 'empty':
      what = `маркер порожній${lateNote}`
      break
    case 'bad-path':
      what = `маркер не містить шляху всередині репозиторію (${verdict.text})${lateNote}`
      break
    case 'target-missing':
      what = `маркер вказує на файл, якого немає${lateNote}`
      doc = verdict.path
      break
    case 'target-stale':
      what = `документ не оновлено під час передачі${lateNote}`
      doc = verdict.path
      break
    case 'ready':
      what = `передача не завершилась${lateNote}`
      doc = verdict.path
      break
  }
  const docNote = doc === undefined ? 'Документ передачі не названо' : `Документ: ${doc}`
  return `Передачу скасовано: ${what}. Контекст не очищено. ${docNote}. Маркер: ${markerPath}`
}

/** The report for a failure before /clear ran: the context is as it was. */
export function failureBeforeClear(reason: string, handoffPath: string | undefined, markerPath: string): string {
  const docNote = handoffPath === undefined ? 'Документ передачі ще не записано' : `Документ: ${handoffPath}`
  return `Передача не завершилась: ${reason}. Контекст не очищено. ${docNote}. Маркер: ${markerPath}`
}

/** The report for a failure after /clear: the whole resume line, to send by hand. */
export function failureAfterClear(reason: string, resume: string): string {
  return `Передача не завершилась: контекст уже очищено, але ${reason}. Надішліть продовження самі:\n${resume}`
}

/** The report for a pending handoff found after its wait ran out (a restart, or a return to it). */
export function expiredText(p: Pending): string {
  const docNote = p.handoffPath === undefined ? 'Документ передачі не названо' : `Документ: ${p.handoffPath}`
  return `Передачу скасовано: її вікно очікування минуло, поки розмова була неактивна. Контекст не очищено. ${docNote}. Маркер: ${p.markerPath}`
}

const docNoteOf = (path: string | undefined): string => (path === undefined ? 'Документ передачі не названо' : `Документ: ${path}`)

/** The report when the mod's /clear ended a session other than the handed-off one. */
export function wrongClearText(p: Pending, endedSessionId: string): string {
  return [
    `Передача не завершилась: /clear мода завершив іншу сесію (${endedSessionId}), а не передану (${p.oldSessionId}); ` +
      `продовження не надіслано. Розмову ${endedSessionId} можна відкрити знову через /resume ${endedSessionId}.`,
    `${docNoteOf(p.handoffPath)}. Маркер: ${p.markerPath}`,
  ].join('\n')
}

/** The report when, right before /clear, another session than the handed-off one was open: /clear was not run. */
export function switchedText(p: Pending, currentSessionId: string): string {
  return [
    `Передачу зупинено: перед /clear відкрита інша сесія (${currentSessionId}), а не передана (${p.oldSessionId}), ` +
      `тож /clear не виконано.`,
    `${docNoteOf(p.handoffPath)}. Маркер: ${p.markerPath}`,
  ].join('\n')
}

/**
 * The report when a /clear the mod did not run (the owner's, or another plugin's) ended the
 * conversation before its handoff was written: the context is cleared and the handoff is over.
 */
export function ownClearText(verdict: MarkerVerdict, p: Pending): string {
  const doc = verdict.kind === 'target-missing' || verdict.kind === 'target-stale' ? verdict.path : undefined
  return [
    `Передачу скасовано: ваш власний /clear завершив розмову до того, як передачу було записано; контекст уже ` +
      `очищено. Розмову ${p.oldSessionId} можна відкрити знову через /resume ${p.oldSessionId}.`,
    `${docNoteOf(doc)}. Маркер: ${p.markerPath}`,
  ].join('\n')
}

/** The answer to a /resume, /branch or /teleport while a handoff of this conversation is under way. */
export function switchRefusedText(command: string): string {
  return (
    `sup-handoff: передача цієї розмови ще триває, а /${command} перемкнув би розмову посеред неї. ` +
    `Дочекайтеся кінця передачі або скасуйте її: /sup-handoff-now cancel.`
  )
}

/** The answer to the owner's /clear while the mod is clearing the context itself. */
export const CLEARING_NOW_TEXT =
  'sup-handoff: передача саме очищує контекст і надсилає продовження; окремий /clear не потрібен.'

// ── automatic handoff ────────────────────────────────────────────────────────────────────────────

/** off asks as before; autopilot hands off by itself while this session owns a live AutoPilot run; always hands off by itself. */
export type AutoMode = 'off' | 'autopilot' | 'always'
export const AUTO_MODES: readonly AutoMode[] = ['off', 'autopilot', 'always']
/** Per PC (production/ is gitignored); only this mod writes it. */
export const AUTO_MODE_PATH = `${MARKER_DIR}/auto-mode.json`
export const RUN_REGISTRY_PATH = 'production/run-dashboard/registry.js'
/** How long the countdown runs before an automatic handoff. */
export const COUNTDOWN_MS = 30_000
export const AUTO_COMMAND = 'sup-handoff-auto'
export const AUTO_USAGE = 'Використання: /sup-handoff-auto [off | autopilot | always]'

const AUTO_LABELS: Record<AutoMode, string> = {
  off: 'вимкнено',
  autopilot: 'під час автопілота',
  always: 'завжди',
}

const AUTO_MEANINGS: Record<AutoMode, string> = {
  off: 'На порозі контексту мод питає, чи передати роботу, як і раніше.',
  autopilot:
    'Поки ця сесія веде живий прогін AutoPilot, на порозі контексту мод передає роботу в чистий контекст сам, ' +
    'після відліку 30 с; без такого прогону питає, як і раніше.',
  always: 'На порозі контексту мод передає роботу в чистий контекст сам, після відліку 30 с, не питаючи.',
}

const CANCEL_HINT = 'Скасувати відлік: /sup-handoff-now cancel.'

export function isAutoMode(value: unknown): value is AutoMode {
  return typeof value === 'string' && (AUTO_MODES as readonly string[]).includes(value)
}

/** The mode in the mode file's text; anything missing, unreadable or unknown is off. */
export function parseAutoMode(text: unknown): AutoMode {
  if (typeof text !== 'string') return 'off'
  try {
    const value: unknown = JSON.parse(text.replace(/^﻿/, ''))
    if (typeof value !== 'object' || value === null || Array.isArray(value)) return 'off'
    const mode = (value as { mode?: unknown }).mode
    return isAutoMode(mode) ? mode : 'off'
  } catch {
    return 'off'
  }
}

/** The mode file's text: `{ "mode": ..., "at": <ms> }`. */
export function autoModeFile(mode: AutoMode, at: number): string {
  return `${JSON.stringify({ mode, at })}\n`
}

/**
 * Whether this session owns a live AutoPilot run: an entry of the run-dashboard registry
 * (`window.REGISTRY = {...}`, written by tools/run_dashboard/run_state.py) with no `finishedAt`,
 * not marked finished, whose `sessionId` is one of this conversation's ids: the current one, or one a
 * /clear left behind (the run records the id it started under, and a handoff gives a new one). A
 * registry that does not parse has none.
 */
export function hasLiveRun(registryText: string, sessionIds: string | readonly string[]): boolean {
  const ids = (typeof sessionIds === 'string' ? [sessionIds] : sessionIds).filter(id => id !== '')
  if (ids.length === 0) return false
  let registry: unknown
  try {
    registry = JSON.parse(
      registryText
        .replace(/^﻿/, '')
        .replace(/^\s*window\.REGISTRY\s*=\s*/, '')
        .replace(/;\s*$/, ''),
    )
  } catch {
    return false
  }
  const runs = (registry as { runs?: unknown } | null)?.runs
  if (!Array.isArray(runs)) return false
  return runs.some(run => {
    if (typeof run !== 'object' || run === null) return false
    const r = run as { sessionId?: unknown; finishedAt?: unknown; status?: unknown }
    const isOpen = (r.finishedAt === undefined || r.finishedAt === null || r.finishedAt === '') && r.status !== 'finished'
    return isOpen && typeof r.sessionId === 'string' && ids.includes(r.sessionId)
  })
}

/** At the point the mod would ask: hand off by itself (after the countdown) instead. */
export function shouldAutoHandOff(mode: AutoMode, hasOwnLiveRun: boolean): boolean {
  return mode === 'always' || (mode === 'autopilot' && hasOwnLiveRun)
}

/** The toast, and transcript line, that starts the countdown. */
export function countdownText(percent: number, target: HandoffTarget = 'clear'): string {
  return `sup-handoff: контекст ${Math.round(percent)}%. Передаю роботу в ${WHERE[target]} за 30 с. Скасувати: /sup-handoff-now cancel`
}

/**
 * The answer to /sup-handoff-auto: `set` is the mode just written, else `current` is shown with how
 * to change it.
 */
export function autoCommandText(set: AutoMode | undefined, current: AutoMode | undefined): string {
  if (set !== undefined) {
    const hint = set === 'off' ? '' : ` ${CANCEL_HINT}`
    return `sup-handoff: авто-handoff тепер ${AUTO_LABELS[set]}. ${AUTO_MEANINGS[set]}${hint}`
  }
  const mode = current ?? 'off'
  return (
    `sup-handoff: авто-handoff зараз ${AUTO_LABELS[mode]}. ${AUTO_MEANINGS[mode]} ` +
    `Змінити: /sup-handoff-auto off | autopilot | always.`
  )
}

/** The answer to /sup-handoff-now cancel during the countdown (or while it is held). */
export function countdownCancelledText(askAt: number): string {
  return `sup-handoff: автоматичну передачу скасовано. Наступний поріг — ${askAt}%.`
}

/** The report for a handoff the owner cancelled with /sup-handoff-now cancel. */
export function cancelledByOwnerText(p: Pending): string {
  return `Передачу скасовано командою /sup-handoff-now cancel. Контекст не очищено. ${docNoteOf(p.handoffPath)}. Маркер: ${p.markerPath}`
}

// ── the handoff target: a new session or a cleared context ──────────────────────────────────────

/**
 * session (the default): the handoff turn starts a new desktop-app session that continues the work,
 * and this one is left as it is, for reading. clear: the mod clears this session's context and the
 * work continues in it. Where no new session can start (a terminal, a refusal) a session handoff
 * falls back to clear.
 */
export type HandoffTarget = 'session' | 'clear'
export const HANDOFF_TARGETS: readonly HandoffTarget[] = ['session', 'clear']
export const DEFAULT_TARGET: HandoffTarget = 'session'
/** Per PC, beside the auto mode's file; only this mod writes it. */
export const TARGET_PATH = `${MARKER_DIR}/target.json`
export const TARGET_COMMAND = 'sup-handoff-target'
export const TARGET_USAGE = 'Використання: /sup-handoff-target [session | clear]'

const TARGET_LABELS: Record<HandoffTarget, string> = {
  session: 'у нову сесію',
  clear: 'очищенням контексту',
}

const TARGET_MEANINGS: Record<HandoffTarget, string> = {
  session:
    'Claude записує передачу й запускає нову сесію, де робота продовжується; ця сесія лишається як є, для читання. ' +
    'Де нову сесію запустити не можна (термінал, відмова застосунку), мод очищує контекст, як раніше.',
  clear: 'Мод очищує контекст цієї сесії, і робота продовжується в ній, як раніше.',
}

export function isHandoffTarget(value: unknown): value is HandoffTarget {
  return typeof value === 'string' && (HANDOFF_TARGETS as readonly string[]).includes(value)
}

/** The target in the target file's text; anything missing, unreadable or unknown is session. */
export function parseTarget(text: unknown): HandoffTarget {
  if (typeof text !== 'string') return DEFAULT_TARGET
  try {
    const value: unknown = JSON.parse(text.replace(/^\uFEFF/, ''))
    if (typeof value !== 'object' || value === null || Array.isArray(value)) return DEFAULT_TARGET
    const target = (value as { target?: unknown }).target
    return isHandoffTarget(target) ? target : DEFAULT_TARGET
  } catch {
    return DEFAULT_TARGET
  }
}

/** The target file's text: `{ "target": ..., "at": <ms> }`. */
export function targetFile(target: HandoffTarget, at: number): string {
  return `${JSON.stringify({ target, at })}\n`
}

/** The answer to /sup-handoff-target: `set` is the target just written, else `current` is shown. */
export function targetCommandText(set: HandoffTarget | undefined, current: HandoffTarget | undefined): string {
  if (set !== undefined) return `sup-handoff: передача тепер ${TARGET_LABELS[set]}. ${TARGET_MEANINGS[set]}`
  const target = current ?? DEFAULT_TARGET
  return (
    `sup-handoff: передача зараз ${TARGET_LABELS[target]}. ${TARGET_MEANINGS[target]} ` +
    `Змінити: /sup-handoff-target session | clear.`
  )
}

/**
 * What a session marker's `new-session:` line says: the new session's id, an explicit none with its
 * reason, or nothing the mod can trust (unclear).
 */
export type NewSession =
  | { kind: 'started'; id: string }
  | { kind: 'none'; reason: string }
  | { kind: 'unclear'; reason: string }

/**
 * The `new-session:` line of a `.session.path` marker (a line after the path): `new-session: <id>`
 * (trailing text after a separator such as ` (started)` is allowed) when the handoff turn started a
 * new session, `new-session: none (<reason>)` when it did not. Anything else is unclear: no line, or
 * a value that is not an id. Only an explicit none lets the mod clear and resume here, since a new
 * session may be running otherwise.
 */
export function parseNewSession(text: string): NewSession {
  const lines = text
    .replace(/^\uFEFF/, '')
    .split(/\r?\n/)
    .map(line => line.trim().replace(/^[`"']+|[`"']+$/g, '').trim())
    .filter(line => line !== '')
  const found = lines.slice(1).find(line => /^new-session\s*:/i.test(line))
  if (found === undefined) return { kind: 'unclear', reason: 'хід передачі не записав рядок new-session' }
  const value = found.replace(/^new-session\s*:/i, '').trim()
  if (/^none\b/i.test(value)) {
    const inner = value
      .replace(/^none\b/i, '')
      .trim()
      .replace(/^\(|\)$/g, '')
      .trim()
    return { kind: 'none', reason: inner === '' ? 'причину не названо' : inner.slice(0, 200) }
  }
  // The desktop app's session ids are `local_` and then letters, digits and dashes; nothing else
  // (`failed (...)`, `null`, `cancelled`) may pass for a started session.
  const id = /^(local_[A-Za-z0-9-]{1,120})(?:\s*[(,;#\-\u2013\u2014].*)?$/.exec(value)?.[1]
  if (id !== undefined) return { kind: 'started', id }
  return { kind: 'unclear', reason: `незрозумілий рядок new-session: ${value.slice(0, 120)}` }
}

/**
 * The report when the handoff turn started a new session: the work goes on there, and this session
 * is left as it is, for reading. Nothing is cleared and no resume line is sent here.
 */
export function continuedText(newSessionId: string, handoffPath: string): string {
  return (
    `sup-handoff: роботу продовжено в новій сесії ${newSessionId}. Документ передачі: ${handoffPath}. ` +
    `Ця сесія лишається як є, для читання; контекст не очищено.`
  )
}

/**
 * The report when the handoff turn's `new-session:` line cannot be trusted: a new session may be
 * running, so nothing is cleared and no resume line is sent.
 */
export function unclearText(reason: string, handoffPath: string): string {
  return (
    `sup-handoff: незрозуміло, чи запущено нову сесію (${reason}). Контекст не очищено, продовження не надіслано. ` +
    `Перевірте список сесій у застосунку: якщо нова сесія є, робота йде там. Документ передачі: ${handoffPath}. ` +
    `Якщо нової сесії немає, напишіть у цій сесії «продовжуй»`
  )
}

/** The report, in the cleared context, when a session-target handoff fell back to clearing. */
export function fallbackText(reason: string, handoffPath: string): string {
  return (
    `sup-handoff: нову сесію не запущено (${reason}), тому контекст очищено і робота продовжується тут. ` +
    `Документ передачі: ${handoffPath}`
  )
}
