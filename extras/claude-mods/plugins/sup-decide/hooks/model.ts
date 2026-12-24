// sup-decide's pure half, kept free of `$` so the tests call it directly: finding the numbered
// list of proposals an answer ends with, the card's labels, the button keys, and the exact words
// each press sends. Owner-facing words are Ukrainian; identifiers and comments are English.
import type { DecideChoice, DecideItem, DecideView } from '../types'

/** What Простіше sends, as the owner's own words. */
export const SIMPLER_TEXT = 'Перекажи свою останню відповідь простіше й коротше.'

/** The three answers per proposal, in the order the card draws them. */
export const CHOICES: readonly DecideChoice[] = ['yes', 'no', 'separate']
/** What each answer's button says. */
export const CHOICE_LABELS: Readonly<Record<DecideChoice, string>> = { yes: 'Так', no: 'Ні', separate: 'Окрема сесія' }
/** How each answer reads in the line Надіслати sends. */
export const CHOICE_WORDS: Readonly<Record<DecideChoice, string>> = { yes: 'так', no: 'ні', separate: 'окрема сесія' }

export const SIMPLER_LABEL = 'Простіше'
export const SEND_LABEL = 'Надіслати'
export const CARD_TITLE = 'Пропозиції з відповіді:'
export const NOTHING_PICKED = 'нічого не вибрано'
/** Put before the chosen answer's label, so the pick shows without colour too. */
export const CHOSEN_MARK = '✓ '
export const SENT_PREFIX = 'Надіслано: '
export const NOTHING_TO_SEND = 'Нічого не надіслано: спершу обери «Так», «Ні» або «Окрема сесія» хоча б для одного пункту.'
export const NOT_SENT = 'Не надіслано'
export const PRESS_FAILED = 'Кнопка не спрацювала'

/** A card holds two to nine proposals: one is a yes-or-no question, ten no longer fit a glance. */
export const MIN_ITEMS = 2
export const MAX_ITEMS = 9
/** The longest label the card shows, ellipsis included. */
export const LABEL_MAX = 120
/** The answer ends with the list when at most this follows it: a closing question, a short note. */
const TAIL_MAX_LINES = 3
const TAIL_MAX_CHARS = 400
/** Only the end of a long answer is searched: the list has to be there. */
const SCAN_MAX_LINES = 400
const LEAD_MAX_LINES = 3

/** What a Button of the band does, by its key. */
export type Action = { kind: 'simpler' } | { kind: 'send' } | { kind: 'pick'; n: number; choice: DecideChoice }

// ── reading the answer's end ────────────────────────────────────────────────

type Line = {
  raw: string
  /** Leading columns, a tab counted as four. */
  indent: number
  isBlank: boolean
  /** A fence of a fenced code block, or a line inside one. */
  isCode: boolean
}

type ListItem = { n: number; text: string }

/** The numbered list an answer ends with, with the line before it and what follows it. */
type Trailing = { items: ListItem[]; lead: string; tail: string }

const FENCE = /^ {0,3}(`{3,}|~{3,})/
/** A list item at the top level: `1.` or `1)` at column 0 or 1 (a nested one is indented more). */
const ITEM = /^ ?(\d{1,2})[.)][ \t]+(\S.*)$/
const BULLET = /^ {0,3}[-*+][ \t]+\S/
const HEADING = /^ {0,3}#{1,6}([ \t]|$)/
const TABLE = /^ {0,3}\|/
const RULE = /^ {0,3}([-*_])([ \t]*\1){2,}[ \t]*$/

function indentOf(raw: string): number {
  let columns = 0
  for (const ch of raw) {
    if (ch === ' ') columns += 1
    else if (ch === '\t') columns += 4
    else break
  }
  return columns
}

function toLines(text: string): Line[] {
  const lines: Line[] = []
  let fence: string | null = null
  for (const raw of text.replace(/\r\n?/g, '\n').split('\n')) {
    const trimmed = raw.trim()
    const base = { raw, indent: indentOf(raw), isBlank: trimmed === '' }
    if (fence !== null) {
      lines.push({ ...base, isCode: true })
      const mark = fence.charAt(0)
      if (trimmed.length >= fence.length && trimmed === mark.repeat(trimmed.length)) fence = null
      continue
    }
    const open = FENCE.exec(raw)
    if (open) fence = open[1] ?? '```'
    lines.push({ ...base, isCode: open !== null })
  }
  return lines
}

function itemOf(line: Line): ListItem | null {
  if (line.isCode) return null
  const match = ITEM.exec(line.raw)
  return match ? { n: Number(match[1]), text: match[2] ?? '' } : null
}

/** What may follow the list: a few short lines of prose, no table, heading, code or other list. */
function isShortTail(lines: readonly Line[]): boolean {
  const filled = lines.filter(line => !line.isBlank)
  if (filled.length > TAIL_MAX_LINES) return false
  if (filled.reduce((sum, line) => sum + line.raw.trim().length, 0) > TAIL_MAX_CHARS) return false
  return filled.every(
    line =>
      !line.isCode &&
      !HEADING.test(line.raw) &&
      !TABLE.test(line.raw) &&
      !BULLET.test(line.raw) &&
      !RULE.test(line.raw),
  )
}

/**
 * The numbered list the answer ends with: consecutive top-level items from 1, each followed only
 * by blank or indented lines (sub-points, a wrapped paragraph), the answer going on after the last
 * item for no more than a short tail. Null for anything else.
 */
function trailingList(text: string): Trailing | null {
  const lines = toLines(text)
  let end = lines.length - 1
  while (end >= 0 && lines[end]?.isBlank) end -= 1
  if (end < 0) return null
  const from = Math.max(0, end - SCAN_MAX_LINES)

  let last = -1
  for (let i = end; i >= from && last < 0; i -= 1) {
    const line = lines[i]
    if (line && itemOf(line)) last = i
  }
  if (last < 0) return null

  // The last item runs on over blank and indented lines; the first line at the margin starts the tail.
  let tailStart = end + 1
  for (let i = last + 1; i <= end; i += 1) {
    const line = lines[i]
    if (!line || line.isBlank || line.indent >= 2) continue
    tailStart = i
    break
  }
  const tail = lines.slice(tailStart, end + 1)
  if (!isShortTail(tail)) return null

  const lastItem = itemOf(lines[last] as Line)
  if (!lastItem) return null
  const items: ListItem[] = [lastItem]
  let first = last
  for (let i = last - 1; i >= from && (items[0]?.n ?? 0) > 1; i -= 1) {
    const line = lines[i]
    if (!line || line.isBlank) continue
    const item = itemOf(line)
    if (item) {
      if (item.n !== (items[0]?.n ?? 0) - 1) return null
      items.unshift(item)
      first = i
      continue
    }
    if (line.indent >= 2) continue
    return null
  }
  if (items[0]?.n !== 1) return null

  const lead: string[] = []
  let i = first - 1
  while (i >= 0 && lines[i]?.isBlank) i -= 1
  while (i >= 0 && lead.length < LEAD_MAX_LINES) {
    const line = lines[i]
    if (!line || line.isBlank || line.isCode) break
    lead.unshift(plain(line.raw))
    i -= 1
  }
  return { items, lead: lead.join(' '), tail: tail.map(line => plain(line.raw)).join(' ').trim() }
}

// ── telling proposals from reports ──────────────────────────────────────────

/** The letters of a word, for word edges: `\b` knows no Cyrillic. */
const L = "a-zа-яіїєґ'’"
const START = `(?:^|[^${L}])`
const END = `(?![${L}])`
const anyOf = (words: readonly string[]): RegExp => new RegExp(words.join('|'))

/** Words before a list that offer what follows on their own: "Пропоную", "Наступні кроки", "I can". */
const OFFER_LEAD = anyOf([
  'пропону',
  'пропозиц',
  'рекоменд',
  'раджу',
  'наступн\\S* (крок|дії|дія|етап|справ)',
  'що далі',
  '(робити|зробити|робимо|беремо|візьмемо) далі',
  'далі (я б|можу|можна|можемо|пропону|варто|зроблю|беру)',
  `^далі${END}`,
  'я б (зробив|зробила|радив|радила|запропонував|запропонувала|взявся|взялася|почав|почала)',
  'можу (ще |також |далі |зараз |тепер )?(зробити|взятися|почати|додати|виправити|перевірити|переписати|підготувати|прибрати)',
  'можемо',
  'на вибір',
  'обери',
  'вибери',
  'вирішуй',
  'твоє рішення',
  'чекаю на (твоє |твою )?(рішення|відповідь|вибір)',
  'propos',
  'suggest',
  'recommend',
  'next steps?',
  'what.?s next',
  `${START}(i|we) (can|could)${END}`,
  'want me to',
  `${START}(should|shall) (i|we)${END}`,
  'your call',
  'to do next',
  'up next',
])

/** Words that offer only where nothing in the same line reports: "можна", "варіанти", "план". */
const MAYBE_LEAD = anyOf([
  'можна',
  'варіант',
  'шлях',
  'план',
  'лишил',
  'залишил',
  'лишає',
  'залишає',
  'треба (ще )?(зробити|вирішити|додати|доробити)',
  `${START}ідеї${END}`,
  `${START}(ideas?|options?|plan|remaining|todo|to-do|follow-?ups?)${END}`,
  'left to do',
])

/** Words before a list that report, explain or instruct: "Що зроблено", "Як це працює", "Щоб спробувати". */
const REPORT_LEAD = anyOf([
  'зроблено',
  'готово',
  'виконано',
  'що (я )?(зробив|зробила|змінив|змінила|додав|додала|виправив|виправила|перевірив|перевірила)',
  'змінено',
  'додано',
  'виправлено',
  'оновлено',
  'знайш',
  'знайден',
  'причин',
  'як (це )?працю',
  '(як|щоб) (спробувати|перевірити|запустити|відтворити)',
  'кроки (для |щоб )?(перевірки|відтворення)',
  'результат',
  'підсумок',
  'висновк',
  'перевірк',
  'файл',
  'коміт',
  'changed',
  'added',
  'fixed',
  `${START}done${END}`,
  'found',
  'finding',
  'summary',
  `${START}results?${END}`,
  'how it works',
  '(how|steps) to (try|verify|reproduce|test|run)',
  'to (try|verify|reproduce|test) it',
  `${START}(files|checks|commits?)${END}`,
])

/** Words of a closing question that asks the owner to act on the list: "Які робимо?", "Виправити всі три?". */
const ASK_TAIL = anyOf([
  `${START}(які|який|яку|яке)${END}`,
  'котр',
  'що з (цього|них)',
  'з них',
  'що далі',
  'обира',
  'обере',
  'вибира',
  'вибере',
  'погодж',
  'підтверд',
  'схвал',
  'згод',
  'можу',
  'можна',
  'хочеш',
  'бажаєш',
  'давай',
  'окей',
  `${START}(ок|так)\\?`,
  // an infinitive or a "we" form: "Виправити всі три?", "Робимо?"
  `[${L}]{2,}(ти|тися|тись|мо)${END}`,
  'which',
  'want',
  'like me to',
  'shall',
  'should',
  'go ahead',
  'proceed',
  'approve',
  'pick',
  'choose',
  'start',
  'continue',
  'sound good',
  'any of',
  `${START}ok(ay)?\\?`,
])

/** An item that asks the owner something open ("Який колір?"): Так or Ні cannot answer it. */
const OPEN_QUESTION = new RegExp(
  `^(який|яка|яке|які|якого|якої|яких|якому|скільки|що|де|коли|хто|чому|навіщо|нащо|як|куди|звідки|` +
    `чий|чия|чиє|чиї|котрий|котра|котре|котрі|which|what|how|where|when|who|why|whose)${END}`,
)

/** A first word in the past tense: "Додав", "Виправлено", "Added". Nouns can look alike; it takes a majority. */
const UK_PAST = /^[а-яіїєґ'’]{2,}[аеиіоуїя]в(ся)?$/
const UK_PARTICIPLE = /^[а-яіїєґ'’]{2,}(ено|ано|єно|ято|ито|уто)$/
const EN_PAST = /^[a-z]{2,}ed$/
const EN_IRREGULAR = /^(wrote|ran|built|made|found|took|sent|kept)$/
const PRONOUNS = new Set(['я', 'ми', 'i', 'we'])

function isOpenQuestion(label: string): boolean {
  const text = label.toLowerCase().replace(/[\s*_)»"”’']+$/, '')
  if (!text.endsWith('?')) return false
  return OPEN_QUESTION.test(text.replace(new RegExp(`^[^${L}]+`), ''))
}

function isPastTense(label: string): boolean {
  const words = label.toLowerCase().match(new RegExp(`[${L}]+`, 'g')) ?? []
  const word = PRONOUNS.has(words[0] ?? '') ? words[1] : words[0]
  if (word === undefined) return false
  if (UK_PAST.test(word) || UK_PARTICIPLE.test(word) || EN_IRREGULAR.test(word)) return true
  return EN_PAST.test(word) && !word.endsWith('eed')
}

/** One line of markdown as plain text: links to their words; emphasis, code marks, heading and quote marks gone. */
export function plain(text: string): string {
  return text
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\*\*|__|~~|`/g, '')
    .replace(/^ {0,3}#{1,6}[ \t]+/, '')
    .replace(/^ {0,3}>[ \t]?/, '')
    .replace(/\s+/g, ' ')
    .trim()
}

function clip(text: string, max: number): string {
  return text.length <= max ? text : `${text.slice(0, max - 1).trimEnd()}…`
}

/**
 * The proposals an answer ends with, or null. The answer must end with a numbered list (two to
 * nine items, numbered from 1, at most a short closing note after it), its items must be no open
 * questions and mostly not in the past tense, and the words around it must offer or ask: a lead
 * such as "Пропоную:" or "Next steps:", or a closing question such as "Які робимо?". A list that
 * reports ("Що зроблено:"), explains ("Як це працює:") or instructs ("Щоб спробувати:") gets none.
 */
export function findProposals(text: string): DecideItem[] | null {
  const list = trailingList(text)
  if (list === null || list.items.length < MIN_ITEMS || list.items.length > MAX_ITEMS) return null
  const labels = list.items.map(item => plain(item.text))
  if (labels.some(isOpenQuestion)) return null
  if (labels.filter(isPastTense).length * 2 > labels.length) return null
  const lead = list.lead.toLowerCase()
  const tail = list.tail.toLowerCase()
  const isAsked = tail.includes('?') && ASK_TAIL.test(tail)
  const isOffered = OFFER_LEAD.test(lead) || (MAYBE_LEAD.test(lead) && !REPORT_LEAD.test(lead))
  if (!isAsked && !isOffered) return null
  return list.items.map((item, i) => ({ n: item.n, label: clip(labels[i] ?? '', LABEL_MAX) }))
}

// ── the band's state and words ──────────────────────────────────────────────

/** The band's view of an answer: its proposals, no picks yet, nothing sent. Null for an empty answer. */
export function viewFor(key: string, answer: string): DecideView | null {
  if (answer.trim() === '') return null
  return { key, items: findProposals(answer), picks: {}, sent: null }
}

/** The view after a press of `choice` on item `n`: picked, or cleared when it was the pick already. */
export function togglePick(view: DecideView, n: number, choice: DecideChoice): DecideView {
  if (view.sent !== null || !view.items?.some(item => item.n === n)) return view
  const picks: Record<string, DecideChoice> = { ...view.picks }
  if (picks[String(n)] === choice) delete picks[String(n)]
  else picks[String(n)] = choice
  return { ...view, picks }
}

/** The line Надіслати sends: "1 — так, 2 — ні, 3 — окрема сесія", picked items only, in order. */
export function pickedText(items: readonly DecideItem[], picks: Readonly<Record<string, DecideChoice>>): string {
  const parts: string[] = []
  for (const item of items) {
    const choice = picks[String(item.n)]
    if (choice !== undefined && CHOICE_WORDS[choice] !== undefined) parts.push(`${item.n} — ${CHOICE_WORDS[choice]}`)
  }
  return parts.join(', ')
}

export function pickKey(n: number, choice: DecideChoice): string {
  return `pick-${n}-${choice}`
}

const PICK_KEY = /^pick-(\d{1,2})-(yes|no|separate)$/

/** What the Button with this key does; null for a key that is none of the band's. */
export function actionOf(key: string): Action | null {
  if (key === 'simpler') return { kind: 'simpler' }
  if (key === 'send') return { kind: 'send' }
  const match = PICK_KEY.exec(key)
  return match ? { kind: 'pick', n: Number(match[1]), choice: match[2] as DecideChoice } : null
}
