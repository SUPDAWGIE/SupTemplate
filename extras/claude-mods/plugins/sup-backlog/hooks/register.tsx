// sup-backlog: /sup-backlog opens a pane beside the transcript, "Що відкрито", with what the owner keeps
// asking the session for: the feedback reports no processing round has stamped and the task records
// still in progress. Each row has "Взяти", which submits "Візьми в роботу: <path>" as the owner's own
// words, and the pane has "Порадь", which asks Claude to pick the three most useful items in plain
// words.
//
// It only reads files: no process, no write. The two folders are read when the pane opens and on
// Оновити, never on a timer, and nothing runs while the pane is closed. Each read lands in $.state,
// which the pane draws from, so a redraw or a hot reload shows the last snapshot.
import { atom, read, update } from 'claude-code'
import type { Hook, Register } from 'claude-code'

import type { BacklogView, Listing, Row, Section, TaskRow } from '../types'
import {
  COLLAPSED_ROWS,
  FEEDBACK_DIR,
  KEYS,
  RULES,
  TASKS_DIR,
  TITLES,
  adviceInput,
  adviceText,
  anchorNames,
  clip,
  feedbackRow,
  isReportName,
  isTaskFolder,
  newestFirst,
  rowDetail,
  sectionNotes,
  shownText,
  takeText,
  taskRow,
  visibleRows,
} from './model'
import type { AnchorFile, FileInfo, Key, Line } from './model'

const PANE = 'sup-backlog'
const TITLE = 'Що відкрито'
/** Files read at once within one section. */
const POOL = 8
/** The same button pressed again within this long is not sent twice. */
const DUPLICATE_MS = 10_000
const TAKE = 'take:'
const MORE = 'more:'
const ADVICE_NOTE = '«Порадь» — три найкорисніші пункти зі списку'
const CADENCE_NOTE = 'Читається при відкритті та кнопкою «Оновити»; лише читає файли, нічого не пише й не запускає'

type Dollar = Parameters<Hook<'session.start'>>[0]
type DataOf<K extends Key> = BacklogView[K] extends Section<infer T> ? T : never
type Outcome<T> = { data: T; error?: undefined } | { error: string; data?: undefined }
/** What reading one entry gave: a row (none when the entry is closed), or its name when it could not be read. */
type Found<R> = { row: R | null; unreadable?: undefined } | { unreadable: string; row?: undefined }

const BLANK = { data: null, error: null, at: null, isLoading: false }
const EMPTY: BacklogView = { feedback: BLANK, tasks: BLANK }
const view = atom({ plugin: 'sup-backlog', key: 'view' } as const, EMPTY)
const expanded = atom({ plugin: 'sup-backlog', key: 'expanded' } as const, { feedback: false, tasks: false })
const sent = atom({ plugin: 'sup-backlog', key: 'sent' } as const, null)

// The module's own: the read in flight per section, whether a read is waiting for its timer, and the
// last text sent. A hot reload drops all three, which only means a second press right after it is
// sent again.
const inFlight: Partial<Record<Key, Promise<void>>> = {}
let lastSent: { text: string; at: number } | null = null
let isScheduled = false

const under = (root: string, rel: string) => `${root.replace(/[\\/]+$/, '')}/${rel}`
/** An error as one short line, without the plugin's name the engine puts in front of the failing call. */
const message = (err: unknown) => clip((err instanceof Error ? err.message : String(err)).replace(/^sup-backlog: /, ''))
const isKey = (value: string): value is Key => (KEYS as readonly string[]).includes(value)

async function readText($: Dollar, path: string): Promise<string> {
  const text = await $.fs.read(path)
  if (typeof text !== 'string') throw new Error(`${path}: not text`)
  return text
}

/** Runs `work` over the items, at most `limit` at a time; results come back in the items' order. */
async function mapPool<T, R>(items: readonly T[], limit: number, work: (item: T) => Promise<R>): Promise<R[]> {
  const results: R[] = []
  let next = 0
  const worker = async () => {
    while (next < items.length) {
      const at = next
      next += 1
      results[at] = await work(items[at] as T)
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker))
  return results
}

function listing<R extends Row>(found: readonly Found<R>[]): Listing<R> {
  const rows: R[] = []
  const unreadable: string[] = []
  for (const one of found) {
    if (one.unreadable !== undefined) unreadable.push(one.unreadable)
    else if (one.row !== null) rows.push(one.row)
  }
  return { rows: newestFirst(rows), hasFolder: true, unreadable: unreadable.sort() }
}

async function readReport($: Dollar, dir: string, entry: FileInfo): Promise<Found<Row>> {
  try {
    return { row: feedbackRow(entry.name, await readText($, `${dir}/${entry.name}`), entry.mtimeMs) }
  } catch {
    return { unreadable: entry.name }
  }
}

async function readFeedback($: Dollar): Promise<Outcome<Listing<Row>>> {
  const dir = under(await $.session.root(), FEEDBACK_DIR)
  if (!(await $.fs.exists(dir))) return { data: { rows: [], hasFolder: false, unreadable: [] } }
  const entries = await $.fs.list(dir)
  const reports = entries.filter(entry => entry.kind === 'file' && isReportName(entry.name))
  return { data: listing(await mapPool(reports, POOL, entry => readReport($, dir, entry))) }
}

async function readTask($: Dollar, dir: string, folder: string): Promise<Found<TaskRow>> {
  try {
    const entries = await $.fs.list(`${dir}/${folder}`)
    const files: AnchorFile[] = []
    for (const name of anchorNames(entries)) {
      const text = await readText($, `${dir}/${folder}/${name}`)
      files.push({ name, text, mtimeMs: entries.find(entry => entry.name === name)?.mtimeMs ?? 0 })
    }
    return { row: taskRow(folder, files) }
  } catch {
    return { unreadable: folder }
  }
}

async function readTasks($: Dollar): Promise<Outcome<Listing<TaskRow>>> {
  const dir = under(await $.session.root(), TASKS_DIR)
  if (!(await $.fs.exists(dir))) return { data: { rows: [], hasFolder: false, unreadable: [] } }
  const entries = await $.fs.list(dir)
  const folders = entries.filter(entry => isTaskFolder(entry.name, entry.kind))
  return { data: listing(await mapPool(folders, POOL, entry => readTask($, dir, entry.name))) }
}

// A plain branch, not a table of readers: the engine accepts $ handed to a named function only.
function readSection<K extends Key>($: Dollar, key: K): Promise<Outcome<DataOf<K>>> {
  const outcome: Promise<Outcome<unknown>> = key === 'feedback' ? readFeedback($) : readTasks($)
  return outcome as Promise<Outcome<DataOf<K>>>
}

/** Rewrites one section of the view; a value stored by an older copy of the module may lack it. */
function patch<K extends Key>($: Dollar, key: K, change: (section: Section<DataOf<K>>) => Section<DataOf<K>>) {
  return update($, view, v => {
    const section = { ...BLANK, ...(v[key] as Section<DataOf<K>> | undefined) }
    return { ...EMPTY, ...v, [key]: change(section) } as BacklogView
  })
}

/** A section after one read: the new data, or the error beside the last good data. */
function settle<T>(before: Section<T>, outcome: Outcome<T>, at: number): Section<T> {
  if (outcome.error === undefined) return { data: outcome.data, error: null, at, isLoading: false }
  return { ...before, error: outcome.error, isLoading: false }
}

/** One read per section at a time: a press while one runs waits for that one. */
function refreshSection<K extends Key>($: Dollar, key: K): Promise<void> {
  const running = inFlight[key]
  if (running) return running
  const job = (async () => {
    await patch($, key, section => ({ ...section, isLoading: true }))
    let outcome: Outcome<DataOf<K>>
    try {
      outcome = await readSection($, key)
    } catch (err) {
      outcome = { error: message(err) }
    }
    const at = await $.clock.now()
    await patch($, key, section => settle(section, outcome, at))
  })().finally(() => {
    delete inFlight[key]
  })
  inFlight[key] = job
  return job
}

/** Reads the two folders; what a button said last is no longer news. */
async function refresh($: Dollar): Promise<void> {
  await update($, sent, () => null)
  await Promise.all(KEYS.map(key => refreshSection($, key)))
}

/**
 * The read starts on a timer, so the command or the press that asked for it returns at once. Presses
 * made before the timer fires share it: two clicks on Оновити are one read.
 */
function scheduleRefresh($: Dollar): void {
  if (isScheduled) return
  isScheduled = true
  $.clock.after(1, () => {
    isScheduled = false
    void refresh($).catch(() => undefined)
  })
}

const isOpen = async ($: Dollar) => (await $.ui.panes()).some(pane => pane.id === PANE)

/** The view has never been read, or every read of it failed. */
const needsRead = (v: BacklogView) => KEYS.every(key => (v[key] as Section<unknown> | undefined)?.data == null)

// ----------------------------------------------------------------------------- the buttons

const note = ($: Dollar, text: string, isError: boolean) => update($, sent, () => ({ text, isError }))

/** Submits the owner's words once the press has returned, so a busy session never holds the click. */
async function submit($: Dollar, text: string): Promise<void> {
  try {
    const result = await $.prompt.submit({ text, asUser: true })
    if (result.drop === undefined) return
    lastSent = null
    await note($, `Не вдалося надіслати: ${clip(result.drop, 120)}`, true)
  } catch (err) {
    lastSent = null
    await note($, `Не вдалося надіслати: ${message(err)}`, true)
  }
}

async function send($: Dollar, text: string, what: string): Promise<void> {
  const now = await $.clock.now()
  if (lastSent !== null && lastSent.text === text && now - lastSent.at < DUPLICATE_MS) {
    await note($, `Вже надіслано: ${what}`, false)
    return
  }
  lastSent = { text, at: now }
  await note($, `Надіслано: ${what}`, false)
  $.clock.after(1, () => void submit($, text))
}

async function take($: Dollar, path: string): Promise<void> {
  const text = takeText(path)
  await send($, text, text)
}

async function advise($: Dollar): Promise<void> {
  const input = adviceInput(await read($, view))
  if (input.note !== undefined) {
    await note($, input.note, input.isError)
    return
  }
  await send($, adviceText(input.lists, input.errors, await $.clock.now()), ADVICE_NOTE)
}

async function toggle($: Dollar, key: string): Promise<void> {
  if (!isKey(key)) return
  await update($, expanded, v => ({ ...v, [key]: !v[key] }))
}

/** Handles a press by its key; false for a key this pane did not draw. A failure is shown, never thrown. */
async function pressed($: Dollar, element: string): Promise<boolean> {
  try {
    if (element === 'refresh') scheduleRefresh($)
    else if (element === 'advise') await advise($)
    else if (element.startsWith(TAKE)) await take($, element.slice(TAKE.length))
    else if (element.startsWith(MORE)) await toggle($, element.slice(MORE.length))
    else return false
  } catch (err) {
    await note($, `Помилка: ${message(err)}`, true).catch(() => undefined)
  }
  return true
}

function timeOfDay(ms: number): string {
  const d = new Date(ms)
  const two = (n: number) => String(n).padStart(2, '0')
  return `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'sup-backlog',
      description: "Відкрити або закрити панель «Що відкрито»: звіти без обробки, задачі в роботі",
    })
    // A reload (or a new copy of the module) with the pane still open reads only if it never has.
    if ((await isOpen($)) && needsRead(await read($, view))) scheduleRefresh($)
    return next(e)
  })

  on('command.run', { command: 'sup-backlog' }, async $ => {
    if (await isOpen($)) {
      await $.ui.close({ id: PANE })
      return { text: 'Панель «Що відкрито» закрито. Відкрити знову: /sup-backlog' }
    }
    const opened = await $.ui.open({ id: PANE, title: TITLE })
    scheduleRefresh($)
    return {
      text: opened.isPlaced
        ? 'Панель «Що відкрито» відкрито: читаю звіти й задачі.'
        : `Панель «Що відкрито» відкрито, але зараз її ніде показати (${opened.reason}).`,
    }
  })

  // The button is handled by its key here rather than by the closure it was drawn with: a redraw
  // between the click and its dispatch would leave that closure's handle behind.
  on('ui.press', { plugin: 'sup-backlog' }, async ($, e, next) => {
    if (e.requestId !== PANE || !(await pressed($, e.element))) return next(e)
    return { element: e.element }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const v = await read($, view)
    const showAll = await read($, expanded)
    const last = await read($, sent)
    const line = ({ text, tone }: Line) =>
      tone === 'dim' ? (
        <Text dimColor>{text}</Text>
      ) : tone ? (
        <Text color={tone === 'ok' ? 'success' : tone === 'warn' ? 'warning' : 'error'}>{text}</Text>
      ) : (
        <Text>{text}</Text>
      )
    const section = (key: Key) => {
      const s: Section<Listing<Row>> = { ...BLANK, ...(v[key] as Section<Listing<Row>> | undefined) }
      const status = s.isLoading ? 'оновлюю…' : s.at !== null ? `о ${timeOfDay(s.at)}` : null
      const rows = s.data?.rows ?? []
      const isExpanded = showAll[key] === true
      const { shown, hidden } = visibleRows(rows, isExpanded)
      const title = s.data !== null && s.data.hasFolder ? `${TITLES[key]} (${rows.length})` : TITLES[key]
      return (
        <Box key={key} flexDirection="column" marginBottom={1}>
          <Box flexDirection="row" gap={1}>
            <Text weight="semibold">{title}</Text>
            {status !== null && <Text dimColor>{status}</Text>}
          </Box>
          <Text dimColor>{RULES[key]}</Text>
          {s.error !== null && (
            <Text color="error">
              {s.data !== null && s.at !== null ? `помилка: ${s.error} (нижче дані о ${timeOfDay(s.at)})` : `помилка: ${s.error}`}
            </Text>
          )}
          {s.data === null ? (
            s.error === null && <Text dimColor>читаю…</Text>
          ) : (
            <Box flexDirection="column">
              {shown.map(item => (
                <Box flexDirection="row" gap={1}>
                  <Button key={`${TAKE}${item.path}`} label="Взяти" onPress={() => void pressed($, `${TAKE}${item.path}`)} />
                  <Text>{item.label}</Text>
                  <Text dimColor>{rowDetail(key, item, s.at ?? 0)}</Text>
                </Box>
              ))}
              {rows.length > COLLAPSED_ROWS && (
                <Box flexDirection="row" gap={1}>
                  {hidden > 0 && <Text dimColor>{shownText(shown.length, rows.length)}</Text>}
                  <Button key={`${MORE}${key}`} label={isExpanded ? 'Менше' : 'Усі'} onPress={() => void pressed($, `${MORE}${key}`)} />
                </Box>
              )}
              {sectionNotes(key, s.data).map(line)}
            </Box>
          )}
        </Box>
      )
    }
    return (
      <Box flexDirection="column" paddingX={1}>
        {last !== null && (last.isError ? <Text color="error">{last.text}</Text> : <Text>{last.text}</Text>)}
        {KEYS.map(section)}
        <Box flexDirection="column">
          <Box flexDirection="row" gap={1}>
            <Button key="refresh" label="Оновити" onPress={() => void pressed($, 'refresh')} />
            <Button key="advise" label="Порадь" onPress={() => void pressed($, 'advise')} />
          </Box>
          <Text dimColor>{CADENCE_NOTE}</Text>
        </Box>
      </Box>
    )
  })
}
