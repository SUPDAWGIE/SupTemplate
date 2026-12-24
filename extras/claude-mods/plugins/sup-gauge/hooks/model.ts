// sup-gauge's pure half, kept free of `$` so the tests call it directly: the colour thresholds, how a
// figure is read and rounded, the words of the line, the cache countdown, the rule for where the line
// is drawn, the arguments of /sup-gauge and the values kept in $.store. Owner-facing words are Ukrainian;
// identifiers and comments are English.

// ── what the mod keeps, and how often it looks ──────────────────────────────

/** The line is read again this often, whatever else happens. */
export const REFRESH_MS = 30_000
export const MINUTE_MS = 60_000
/** The machine-wide switch: false when /sup-gauge off was typed, absent or true otherwise. */
export const STORE_ENABLED = 'enabled'
/** One key per session, `turn:<session id>`: the time its last main-loop turn ended. */
export const TURN_KEY_PREFIX = 'turn:'
/** A mark of a session that has been quiet this long is dropped at the next start. */
export const TURN_MARK_TTL_MS = 7 * 24 * 60 * MINUTE_MS
/** A subscription keeps the main conversation's cache for an hour, an API key for five minutes. */
export const DEFAULT_CACHE_MINUTES = 60
export const MAX_CACHE_MINUTES = 60

// ── the thresholds ──────────────────────────────────────────────────────────

/** The context warns from this percent (where the handoff mod asks) and turns red from CONTEXT_RED. */
export const CONTEXT_WARN = 40
export const CONTEXT_RED = 60
/** A limit window, five-hour or weekly, warns from this percent and turns red from LIMIT_RED. */
export const LIMIT_WARN = 70
export const LIMIT_RED = 90

export type Level = 'ok' | 'warn' | 'red'

/**
 * The level of a figure as the line shows it: on the rounded number, so 59.5 reads "60%" and is
 * red, and the number on screen and its colour never disagree.
 */
function levelOf(percent: number, warnAt: number, redAt: number): Level {
  const shown = Math.round(percent)
  if (shown >= redAt) return 'red'
  if (shown >= warnAt) return 'warn'
  return 'ok'
}

export const contextLevel = (percent: number): Level => levelOf(percent, CONTEXT_WARN, CONTEXT_RED)
export const limitLevel = (percent: number): Level => levelOf(percent, LIMIT_WARN, LIMIT_RED)

// ── reading $.session.usage() ───────────────────────────────────────────────

/** The percents the line shows, each a whole number from 0 to 100; a figure the engine lacks is absent. */
export type Figures = { context?: number; fiveHour?: number; sevenDay?: number }

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

function percentOf(value: unknown): number | undefined {
  if (typeof value !== 'number' || !Number.isFinite(value)) return undefined
  return Math.min(100, Math.max(0, Math.round(value)))
}

/**
 * The figures of a `$.session.usage()` answer (or of a `session.measure` event, which has the same
 * shape): the context percent and the five-hour and seven-day windows. Other windows, such as a
 * gateway's spend limit, are left out; of two readings of one window the higher stands; a value
 * that is no number is a figure the engine lacks.
 */
export function figuresOf(usage: unknown): Figures {
  const figures: Figures = {}
  if (!isRecord(usage)) return figures
  const context = isRecord(usage.context) ? percentOf(usage.context.percent) : undefined
  if (context !== undefined) figures.context = context
  if (!Array.isArray(usage.rateLimits)) return figures
  for (const entry of usage.rateLimits) {
    if (!isRecord(entry)) continue
    const key = entry.kind === 'five_hour' ? 'fiveHour' : entry.kind === 'seven_day' ? 'sevenDay' : undefined
    const percent = percentOf(entry.percentUsed)
    if (key === undefined || percent === undefined) continue
    figures[key] = Math.max(figures[key] ?? 0, percent)
  }
  return figures
}

// ── the cache countdown ─────────────────────────────────────────────────────

/**
 * Whole minutes until the prompt cache goes cold, counted from the end of the last turn and rounded
 * up so the line never says zero before it is cold: undefined when no turn has ended yet, 0 once the
 * lifetime has passed. A clock that stepped back counts as a turn that has just ended.
 */
export function minutesToCold(at: number | undefined, now: number, ttlMinutes: number): number | undefined {
  if (at === undefined) return undefined
  const left = ttlMinutes * MINUTE_MS - Math.max(0, now - at)
  return left <= 0 ? 0 : Math.ceil(left / MINUTE_MS)
}

/**
 * Whether a finished main-loop turn warmed the prompt cache. An answer, an interruption and a refusal
 * all reached the model. A turn that ended on an API error with no response counted (an expired
 * sign-in, a rejected request) sent nothing the cache could keep, so it must not restart the countdown.
 */
export function warmedCache(reason: string, hasUsage: boolean): boolean {
  return reason !== 'error' || hasUsage
}

// ── the words of the line ───────────────────────────────────────────────────

/**
 * `$.ui.status` takes plain text, so a colour cannot be applied to the line itself: a warning is a
 * yellow circle after its figure, a red one a red circle. Each is one code point that draws as an emoji
 * by default, so the line needs no variation selector or joiner, which text sanitizing may drop.
 */
export const WARN_MARK = '\u{1F7E1}'
export const RED_MARK = '\u{1F534}'
const MARKS: Readonly<Record<Level, string>> = { ok: '', warn: ` ${WARN_MARK}`, red: ` ${RED_MARK}` }
const SEPARATOR = ' · '

/**
 * The gauge: `Контекст 63% 🔴 · 5 год 72% 🟡 · 7 дн 12% · кеш 41 хв`. A segment whose figure is
 * missing is left out, `minutes` undefined leaves the cache out, 0 says it is cold; undefined when
 * nothing at all is known.
 */
export function gaugeText(figures: Figures, minutes: number | undefined): string | undefined {
  const parts: string[] = []
  if (figures.context !== undefined) {
    parts.push(`Контекст ${Math.round(figures.context)}%${MARKS[contextLevel(figures.context)]}`)
  }
  if (figures.fiveHour !== undefined) {
    parts.push(`5 год ${Math.round(figures.fiveHour)}%${MARKS[limitLevel(figures.fiveHour)]}`)
  }
  if (figures.sevenDay !== undefined) {
    parts.push(`7 дн ${Math.round(figures.sevenDay)}%${MARKS[limitLevel(figures.sevenDay)]}`)
  }
  if (minutes !== undefined) parts.push(minutes > 0 ? `кеш ${minutes} хв` : 'кеш холодний')
  return parts.length === 0 ? undefined : parts.join(SEPARATOR)
}

// ── where the line is drawn ─────────────────────────────────────────────────

export type Placement = 'draw' | 'no-surface' | 'statusline'

/**
 * Whether the settings hold a status line of the owner's own: a `statusLine` with a command to run.
 * `$.settings.read()` answers the merge of every settings file, so a user, project, local or managed
 * `statusLine` counts alike.
 */
export function hasStatusLine(settings: unknown): boolean {
  if (!isRecord(settings)) return false
  const line = settings.statusLine
  return isRecord(line) && typeof line.command === 'string' && line.command.trim() !== ''
}

/**
 * The desktop app always gets the line (the settings are not even read for it); a terminal gets it only
 * when there is no `statusLine`, so the owner's own line is never doubled, and a terminal that shares
 * the session with another surface keeps that rule. A session shown nowhere, or only on a phone or in
 * an editor, gets none.
 */
export function placementFor(surfaces: readonly string[], hasLine: boolean): Placement {
  const hasTerminal = surfaces.includes('terminal')
  if (!hasTerminal && !surfaces.includes('desktop')) return 'no-surface'
  return hasTerminal && hasLine ? 'statusline' : 'draw'
}

// ── /sup-gauge ──────────────────────────────────────────────────────────────

export const COMMAND_HINT = '[on|off]'
export const COMMAND_DESCRIPTION =
  'Датчик контексту й лімітів під полем вводу: /sup-gauge on вмикає, /sup-gauge off вимикає, без аргументів показує стан'

export type Command = { kind: 'on' } | { kind: 'off' } | { kind: 'show' } | { kind: 'usage' }

const ON_WORDS: ReadonlySet<string> = new Set(['on', 'увімкнути'])
const OFF_WORDS: ReadonlySet<string> = new Set(['off', 'вимкнути'])

export function parseCommand(args: string): Command {
  const word = args.trim().toLowerCase()
  if (word === '' || word === 'status') return { kind: 'show' }
  if (ON_WORDS.has(word)) return { kind: 'on' }
  if (OFF_WORDS.has(word)) return { kind: 'off' }
  return { kind: 'usage' }
}

/** What the last draw came to, so /sup-gauge can say where the line is, or why it is not. */
export type Outcome =
  | { kind: 'off' }
  | { kind: 'shown'; text: string }
  | { kind: 'no-data' }
  | { kind: 'no-surface' }
  | { kind: 'statusline' }
  | { kind: 'no-settings' }

export const ENABLED_TEXT = 'Датчик увімкнено на цій машині.'
export const DISABLED_TEXT = 'Датчик вимкнено на цій машині. /sup-gauge on вмикає його знову.'
export const USAGE_TEXT =
  'Використання: /sup-gauge on вмикає датчик, /sup-gauge off вимикає його, /sup-gauge без аргументів показує стан. Перемикач діє для всіх сесій на цій машині.'
const NO_DATA_TEXT = 'Даних ще немає: вони з’являться після першої відповіді Claude.'
const NO_SURFACE_TEXT = 'Тут його не видно: сесія зараз ніде не відображається (ні в терміналі, ні в застосунку Claude).'
const STATUSLINE_TEXT =
  'Тут його не видно: у налаштуваннях є statusLine, а в терміналі датчик малюється лише без нього. У застосунку Claude він показується завжди.'
const NO_SETTINGS_TEXT = 'Тут його не видно: не вдалося прочитати налаштування, тож невідомо, чи є в них statusLine.'

function sentenceOf(outcome: Outcome): string {
  switch (outcome.kind) {
    case 'shown':
      return `У рядку стану зараз: «${outcome.text}»`
    case 'no-data':
      return NO_DATA_TEXT
    case 'no-surface':
      return NO_SURFACE_TEXT
    case 'statusline':
      return STATUSLINE_TEXT
    case 'no-settings':
      return NO_SETTINGS_TEXT
    case 'off':
      return ''
  }
}

/** The answer to /sup-gauge; `error` is the last failed read, named so a missing line can be traced. */
export function replyText(command: Command, outcome: Outcome, error?: string): string {
  if (command.kind === 'usage') return USAGE_TEXT
  if (command.kind === 'off' || outcome.kind === 'off') return DISABLED_TEXT
  const parts = [ENABLED_TEXT, sentenceOf(outcome)]
  if (error !== undefined) parts.push(`Остання помилка читання: ${error}`)
  return parts.join(' ')
}

/** A switch that could not be written to $.store is not applied: the gauge stays as it was. */
export function saveFailedText(error: string, isEnabled: boolean): string {
  return `Не вдалося зберегти перемикач: ${error}. Датчик лишається ${isEnabled ? 'увімкненим' : 'вимкненим'}.`
}

// ── values kept in $.store ──────────────────────────────────────────────────

export const turnKey = (sessionId: string): string => `${TURN_KEY_PREFIX}${sessionId}`

/** A stored turn mark is a time in ms; anything else is no mark. */
export function readTurnMark(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : undefined
}

/** Whether a stored mark is unreadable or older than a week, and so due to be dropped. */
export function isStaleMark(value: unknown, now: number): boolean {
  const at = readTurnMark(value)
  return at === undefined || now - at > TURN_MARK_TTL_MS
}

/** The `cacheMinutes` option as a whole number of minutes from 1 to 60; 60 when it is no number. */
export function configuredCacheMinutes(value: unknown): number {
  const n = typeof value === 'number' ? value : typeof value === 'string' && value.trim() !== '' ? Number(value) : Number.NaN
  if (!Number.isFinite(n)) return DEFAULT_CACHE_MINUTES
  return Math.min(MAX_CACHE_MINUTES, Math.max(1, Math.round(n)))
}

/** One short line of an error's message, for a debug line or a reply. */
export function shortError(err: unknown): string {
  return String((err as { message?: unknown } | undefined)?.message ?? err)
    .replace(/\s+/g, ' ')
    .slice(0, 160)
}
