// The pure half of the mod: the rules that decide what is open (a report without a processed key, a
// record with an open status), the ages, the lines the pane draws besides the rows, and the two texts
// its buttons submit. No `$` here, so the tests can check every rule on files held in memory.
// Owner-facing words are Ukrainian; file names, status words and the files' own terms (frontmatter,
// processed) stay as the files spell them.
import type { BacklogView, Listing, Row, Section, TaskRow } from '../types'

export type Tone = 'ok' | 'warn' | 'error' | 'dim'
export type Line = { text: string; tone?: Tone }
/** What `$.fs.list` reports about one entry, reduced to what the rules read. */
export type FileInfo = { name: string; kind: string; mtimeMs: number }
/** One task record file as read: its name in the folder, its text and its modification time. */
export type AnchorFile = { name: string; text: string; mtimeMs: number }
export type Key = 'feedback' | 'tasks'
/** The two sections' last good listings; null where a section has none. */
export type Lists = { feedback: Listing<Row> | null; tasks: Listing<TaskRow> | null }

export const KEYS: readonly Key[] = ['feedback', 'tasks']
/** A task record is in progress while its frontmatter status is one of these. */
export const OPEN_STATUSES: readonly string[] = ['wip', 'active', 'design', 'owner-review']
export const FEEDBACK_DIR = 'docs/feedback'
export const TASKS_DIR = 'docs/tasks'
/** The files that carry a task's status, in the order they win a tie: design.md anchors a feature, README.md the rest. */
export const ANCHORS: readonly string[] = ['design.md', 'README.md']
/** Rows a section shows before Усі. */
export const COLLAPSED_ROWS = 8
/** Rows per section that Порадь puts in front of Claude. */
export const ADVICE_ROWS = 10

export const TITLES: Record<Key, string> = {
  feedback: 'Звіти без обробки',
  tasks: 'Задачі в роботі',
}

const lastOf = OPEN_STATUSES[OPEN_STATUSES.length - 1] ?? ''
/** The line under each title: the rule that put a row in the section. */
export const RULES: Record<Key, string> = {
  feedback: 'у frontmatter немає processed:',
  tasks: `status: ${OPEN_STATUSES.slice(0, -1).join(', ')} або ${lastOf}`,
}

const MISSING: Record<Key, string> = {
  feedback: `Теки ${FEEDBACK_DIR} немає (сесію відкрито не в корені проєкту?)`,
  tasks: `Теки ${TASKS_DIR} немає (сесію відкрито не в корені проєкту?)`,
}

const EMPTY: Record<Key, string> = {
  feedback: 'Необроблених звітів немає',
  tasks: 'Задач у роботі немає',
}

const DAY_MS = 86_400_000
const DATE_KEYS = ['updated', 'created', 'date'] as const

export function clip(text: string, room = 200): string {
  const flat = text.replace(/\s+/g, ' ').trim()
  return flat.length <= room ? flat : `${flat.slice(0, room - 1)}…`
}

// ----------------------------------------------------------------------------- frontmatter

const KEY_LINE = /^([A-Za-z_][A-Za-z0-9_.-]*)[ \t]*:(.*)$/

/** A frontmatter value without its quotes or its trailing comment. */
function cleanValue(raw: string): string {
  const value = raw.trim()
  const quote = value[0]
  if (quote === '"' || quote === "'") {
    const end = value.indexOf(quote, 1)
    return end > 0 ? value.slice(1, end) : value.slice(1).trim()
  }
  if (value.startsWith('#')) return ''
  const hash = value.search(/\s#/)
  return (hash >= 0 ? value.slice(0, hash) : value).trim()
}

/**
 * The top-level keys of a leading `---` block, or null when the text has none. Only a line that
 * starts at column 0 with `key:` is a key (the first of two equal keys wins); indented lines, list
 * items and comments are not, and neither is anything after the closing line. An opening line that
 * never closes is not a frontmatter block.
 */
export function parseFrontmatter(text: string): Map<string, string> | null {
  const lines = text.replace(/^\uFEFF/, '').split(/\r?\n/)
  if (lines[0]?.trim() !== '---') return null
  const keys = new Map<string, string>()
  for (let i = 1; i < lines.length; i += 1) {
    const line = lines[i] ?? ''
    if (line.trim() === '---') return keys
    const found = KEY_LINE.exec(line)
    const key = found?.[1]
    if (key !== undefined && !keys.has(key)) keys.set(key, cleanValue(found?.[2] ?? ''))
  }
  return null
}

/** The first of these keys that holds a date, as local midnight. */
function firstDay(frontmatter: Map<string, string> | null, keys: readonly string[]): number | null {
  for (const key of keys) {
    const value = frontmatter?.get(key)
    const day = value === undefined ? null : parseDay(value)
    if (day !== null) return day
  }
  return null
}

// ----------------------------------------------------------------------------- dates and ages

/** A `YYYY-MM-DD` at the start of a name or a value, as local midnight; null for anything else or an impossible date. */
export function parseDay(value: string): number | null {
  const found = /^(\d{4})-(\d{2})-(\d{2})(?!\d)/.exec(value)
  if (!found) return null
  const year = Number(found[1])
  const month = Number(found[2])
  const date = Number(found[3])
  const at = new Date(year, month - 1, date)
  const isReal = at.getFullYear() === year && at.getMonth() === month - 1 && at.getDate() === date
  return isReal ? at.getTime() : null
}

/** Whole calendar days from the date of `from` to the date of `to`, both on the local clock. */
function calendarDays(from: number, to: number): number {
  const a = new Date(from)
  const b = new Date(to)
  const first = Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())
  const second = Date.UTC(b.getFullYear(), b.getMonth(), b.getDate())
  return Math.round((second - first) / DAY_MS)
}

/**
 * How old an item is, in coarse steps so the text changes rarely. A calendar date (`isDay`) is
 * aged in whole days (today, yesterday, then the count); an instant to the minute, hour or day.
 */
export function ageText(at: number | null, isDay: boolean, now: number): string {
  if (at === null) return '—'
  if (isDay) {
    const days = calendarDays(at, now)
    return days <= 0 ? 'сьогодні' : days === 1 ? 'вчора' : `${days} дн`
  }
  const seconds = Math.max(0, Math.floor((now - at) / 1000))
  if (seconds < 60) return 'щойно'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} хв`
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} год`
  return `${Math.floor(seconds / 86_400)} дн`
}

// ----------------------------------------------------------------------------- which entries count

export const isReportName = (name: string): boolean =>
  /\.md$/i.test(name) && !name.startsWith('.') && !/[\\/]/.test(name) && name.toLowerCase() !== 'readme.md'

export const isTaskFolder = (name: string, kind: string): boolean =>
  kind === 'dir' && !name.startsWith('.') && !name.startsWith('_')

/** The task record files a folder holds, in the order they win a tie. */
export function anchorNames(files: readonly FileInfo[]): string[] {
  return ANCHORS.flatMap(anchor => {
    const found = files.find(file => file.kind === 'file' && file.name.toLowerCase() === anchor.toLowerCase())
    return found === undefined ? [] : [found.name]
  })
}

// ----------------------------------------------------------------------------- the rows

/**
 * A report in docs/feedback is open until a processing round writes `processed:` into its
 * frontmatter. The key counts with any value, or none, as the SessionStart banner counts it, but
 * only inside the leading block. Dated by its name, else its date or created key, else its file time.
 */
export function feedbackRow(name: string, text: string, mtimeMs: number): Row | null {
  const frontmatter = parseFrontmatter(text)
  if (frontmatter?.has('processed')) return null
  const day = parseDay(name) ?? firstDay(frontmatter, ['date', 'created'])
  const at = day ?? (mtimeMs > 0 ? mtimeMs : null)
  return { path: `${FEEDBACK_DIR}/${name}`, label: name, at, isDay: day !== null }
}

const anchorRank = (name: string): number => {
  const rank = ANCHORS.findIndex(anchor => anchor.toLowerCase() === name.toLowerCase())
  return rank < 0 ? ANCHORS.length : rank
}

/**
 * One task folder is one row, taken from the record files with an open status: the one updated
 * last, and design.md when they were updated together. Dated by updated, else created, else date,
 * else the file's own time.
 */
export function taskRow(folder: string, files: readonly AnchorFile[]): TaskRow | null {
  const open = files.flatMap(file => {
    const frontmatter = parseFrontmatter(file.text)
    const status = (frontmatter?.get('status') ?? '').toLowerCase()
    if (!OPEN_STATUSES.includes(status)) return []
    const day = firstDay(frontmatter, DATE_KEYS)
    const at = day ?? (file.mtimeMs > 0 ? file.mtimeMs : null)
    return [{ name: file.name, status, at, isDay: day !== null }]
  })
  open.sort((a, b) => (b.at ?? -Infinity) - (a.at ?? -Infinity) || anchorRank(a.name) - anchorRank(b.name))
  const best = open[0]
  if (best === undefined) return null
  return { path: `${TASKS_DIR}/${folder}/${best.name}`, label: folder, at: best.at, isDay: best.isDay, status: best.status }
}

/** Newest first; a row without a date last; equal dates by name. The input is left alone. */
export function newestFirst<R extends Row>(rows: readonly R[]): R[] {
  return [...rows].sort(
    (a, b) => (b.at ?? -Infinity) - (a.at ?? -Infinity) || (a.label < b.label ? -1 : a.label > b.label ? 1 : 0),
  )
}

// ----------------------------------------------------------------------------- what the pane draws

export function visibleRows<R>(rows: readonly R[], isExpanded: boolean): { shown: R[]; hidden: number } {
  if (isExpanded || rows.length <= COLLAPSED_ROWS) return { shown: [...rows], hidden: 0 }
  return { shown: rows.slice(0, COLLAPSED_ROWS), hidden: rows.length - COLLAPSED_ROWS }
}

export const shownText = (shown: number, total: number): string => `показано ${shown} з ${total}`

/** The dim text after a row's name: its age, with a record's status in front of it. */
export function rowDetail(key: Key, row: Row, now: number): string {
  const age = ageText(row.at, row.isDay, now)
  if (key === 'tasks') return `${(row as TaskRow).status} · ${age}`
  return age
}

/** The lines a section shows besides its rows: a missing folder, an empty one, entries it could not read. */
export function sectionNotes(key: Key, listing: Listing<Row>): Line[] {
  if (!listing.hasFolder) return [{ text: MISSING[key], tone: 'dim' }]
  const lines: Line[] = listing.rows.length === 0 ? [{ text: EMPTY[key], tone: 'dim' }] : []
  const count = listing.unreadable.length
  if (count > 0) {
    const names = listing.unreadable.slice(0, 3).join(', ')
    lines.push({ text: `не вдалося прочитати (${count}): ${names}${count > 3 ? ', …' : ''}`, tone: 'warn' })
  }
  return lines
}

// ----------------------------------------------------------------------------- the two submitted texts

/** What "Взяти" submits, as the owner's own words. */
export const takeText = (path: string): string => `Візьми в роботу: ${path}`

const ASK =
  'Порадь, що з відкритого взяти першим: вибери з цього списку три найкорисніші пункти й поясни простими словами, ' +
  'чому саме вони (без жаргону, одним реченням на пункт). Це список із панелі «Що відкрито», найновіші першими.'

function adviceBlock(key: Key, listing: Listing<Row> | null, error: string | undefined, now: number): string[] {
  const title = TITLES[key]
  if (listing === null) {
    return [error === undefined ? `${title}: ще не прочитано` : `${title}: не вдалося прочитати (${error})`]
  }
  if (!listing.hasFolder) return [`${title}: теки немає`]
  if (listing.rows.length === 0) return [`${title}: немає`]
  const rows = listing.rows.slice(0, ADVICE_ROWS).map(row => `- ${row.path} · ${rowDetail(key, row, now)}`)
  const left = listing.rows.length - ADVICE_ROWS
  return [`${title} (${listing.rows.length}):`, ...rows, ...(left > 0 ? [`- ще не показано: ${left}`] : [])]
}

/**
 * What "Порадь" submits: the ask in plain words, then every section with its count and its newest
 * rows. A section with no listing is named as unread or as failed (`errors`), not left out.
 */
export function adviceText(lists: Lists, errors: Partial<Record<Key, string>>, now: number): string {
  const lines = [ASK]
  for (const key of KEYS) lines.push('', ...adviceBlock(key, lists[key], errors[key], now))
  return lines.join('\n')
}

export type AdviceInput =
  | { note: string; isError: boolean; lists?: undefined; errors?: undefined }
  | { note?: undefined; isError?: undefined; lists: Lists; errors: Partial<Record<Key, string>> }

/**
 * What "Порадь" can do with the pane as it stands: say why there is nothing to ask about (no read
 * has landed, every read failed, nothing is open), or hand over the listings and the errors of the
 * sections that have none.
 */
export function adviceInput(view: BacklogView): AdviceInput {
  const sections = KEYS.map(key => (view[key] as Section<Listing<Row>> | undefined) ?? null)
  const loaded = sections.filter(section => section?.data != null)
  if (loaded.length === 0) {
    const failed = sections.some(section => section?.error != null)
    return failed
      ? { note: 'Нічого радити: список не вдалося прочитати', isError: true }
      : { note: 'Список ще читається: спробуй за мить', isError: false }
  }
  if (loaded.every(section => (section?.data?.rows.length ?? 0) === 0)) {
    return { note: 'Нічого радити: відкритого немає', isError: false }
  }
  const lists: Lists = {
    feedback: view.feedback?.data ?? null,
    tasks: view.tasks?.data ?? null,
  }
  const errors: Partial<Record<Key, string>> = {}
  for (const key of KEYS) {
    const error = view[key]?.error
    if (lists[key] === null && error != null) errors[key] = error
  }
  return { lists, errors }
}
