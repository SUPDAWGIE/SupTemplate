// The files the tests read, as a temp tree would hold them: feedback reports and task records
// written in the shapes real checkouts have (see the comment on each), with every date counted back from NOW so the expected ages hold in any time zone. The tests state the
// expected texts as literals; nothing here computes what the mod must show.
import type { Entry } from './tree'

export const MIN = 60_000
export const HOUR = 60 * MIN
export const DAY = 24 * HOUR
/** 2026-10-20 12:00 on the local clock: whole calendar days then count the same in every zone. */
export const NOW = new Date(2026, 9, 20, 12, 0, 0).getTime()
export const ROOT = 'D:/fixture/project'

const two = (n: number): string => String(n).padStart(2, '0')

/** 'YYYY-MM-DD' of the local calendar day `days` before NOW's day. */
export function day(days: number): string {
  const d = new Date(2026, 9, 20 - days)
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`
}

/** A frontmatter block; `eol` '\r\n' gives the CRLF files an editor on Windows writes. */
export function front(lines: string[], body = '## Smooth\n- it worked\n', eol = '\n'): string {
  return ['---', ...lines, '---', ''].join(eol) + body.replace(/\n/g, eol)
}

// ----------------------------------------------------------------------------- feedback reports

/**
 * The report names by case. Each open one has its own calendar day so the newest-first order is
 * fixed: openWiki (today), openDate, noFrontmatter, unclosed, created, bodyMention, nested, commented;
 * noDate carries no date at all and is dated by its file's modification time (30 minutes ago).
 */
export const FB = {
  openWiki: `${day(0)}-open-wiki-style.md`,
  closedCrlf: `${day(1)}-closed-crlf.md`,
  openDate: `${day(2)}-open-date-style.md`,
  closedBom: `${day(3)}-closed-bom.md`,
  noFrontmatter: `${day(4)}-no-frontmatter.md`,
  unclosed: `${day(5)}-unclosed-frontmatter.md`,
  created: 'undated-name-created-key.md',
  bodyMention: `${day(7)}-body-mentions-processed.md`,
  nested: `${day(8)}-nested-processed.md`,
  commented: `${day(9)}-commented-processed.md`,
  closedEmpty: `${day(10)}-closed-empty-value.md`,
  closedTight: `${day(11)}-closed-no-space.md`,
  noDate: 'no-date-anywhere.md',
} as const

export const FEEDBACK_OPEN_NEWEST_FIRST = [
  FB.noDate,
  FB.openWiki,
  FB.openDate,
  FB.noFrontmatter,
  FB.unclosed,
  FB.created,
  FB.bodyMention,
  FB.nested,
  FB.commented,
]

export const FEEDBACK_FILES: Record<string, Entry> = {
  // the README of the folder is not a report
  'README.md': front(['type: reference', 'status: active', 'created: 2026-07-26', 'updated: 2026-07-26']),
  // wiki-style frontmatter: no processed key
  [FB.openWiki]: front([
    'type: reference',
    'status: active',
    `created: ${day(0)}`,
    `updated: ${day(0)}`,
    'tags: [feedback, tooling]',
    'session: search-index (round 3)',
  ]),
  // date-style frontmatter with trailing comments
  [FB.openDate]: front([
    `date: ${day(2)}`,
    'session: filter-panel',
    'kind: [verify, workflow]',
    'tools_used: [linter, browser]   # this segment only',
    'rounds_lost: 9',
  ]),
  // the stamp a processing round appends; CRLF
  [FB.closedCrlf]: front([`date: ${day(1)}`, 'session: login-form', 'rounds_lost: 0', `processed: ${day(0)}`], undefined, '\r\n'),
  // a byte order mark before the opening line
  [FB.closedBom]: `\uFEFF${front([`date: ${day(3)}`, `processed: ${day(2)}`])}`,
  // no frontmatter at all: no processed key either
  [FB.noFrontmatter]: '# A report that forgot its frontmatter\n\nprocessed everything by hand.\n',
  // an opening --- that never closes is not a frontmatter block
  [FB.unclosed]: `---\ndate: ${day(5)}\nprocessed: ${day(4)}\n\n## Smooth\n- the closing line is missing\n`,
  // no date in the name: the created key dates it
  [FB.created]: front(['type: reference', 'status: active', `created: ${day(6)}`, 'tags: [feedback]']),
  // the word at the start of a body line is not a frontmatter key
  [FB.bodyMention]: front([`date: ${day(7)}`, 'session: banner'], '## Smooth\nprocessed: 2026-10-01 was typed into the body\n'),
  // an indented key belongs to its parent mapping, not to the frontmatter
  [FB.nested]: front([`date: ${day(8)}`, 'meta:', `  processed: ${day(7)}`]),
  // a commented-out stamp is no stamp
  [FB.commented]: front([`date: ${day(9)}`, `# processed: ${day(8)}`]),
  // the key with nothing after it still counts, as the SessionStart banner's grep counts it
  [FB.closedEmpty]: front([`date: ${day(10)}`, 'processed:']),
  [FB.closedTight]: front([`date: ${day(11)}`, `processed:${day(10)}`]),
  // no date in the name or the frontmatter: dated by the file's modification time
  [FB.noDate]: { text: front(['session: no-dates']), mtimeMs: NOW - 30 * MIN },
  // not reports
  'notes.txt': 'processed: not a markdown file\n',
  'archive/2026-01-01-nested.md': front(['date: 2026-01-01']),
}

// ----------------------------------------------------------------------------- task records

export type TaskCase = { folder: string; path: string; status: string; days: string }

/**
 * Task folders by case. The open ones, newest first: kilo (no dates, modified 2 hours ago), alpha,
 * charlie, bravo, delta, echo, foxtrot, golf, hotel, india, juliet, sierra. A folder is one row even
 * when README.md and design.md are both open: the one updated last, design.md on a tie.
 */
export const TASKS_OPEN_NEWEST_FIRST: TaskCase[] = [
  { folder: 'kilo', path: 'docs/tasks/kilo/README.md', status: 'wip', days: '2 год' },
  { folder: 'alpha', path: 'docs/tasks/alpha/README.md', status: 'wip', days: 'вчора' },
  { folder: 'charlie', path: 'docs/tasks/charlie/README.md', status: 'active', days: '2 дн' },
  { folder: 'bravo', path: 'docs/tasks/bravo/design.md', status: 'design', days: '3 дн' },
  { folder: 'delta', path: 'docs/tasks/delta/design.md', status: 'wip', days: '4 дн' },
  { folder: 'echo', path: 'docs/tasks/echo/design.md', status: 'wip', days: '5 дн' },
  { folder: 'foxtrot', path: 'docs/tasks/foxtrot/README.md', status: 'wip', days: '7 дн' },
  { folder: 'golf', path: 'docs/tasks/golf/README.md', status: 'owner-review', days: '9 дн' },
  { folder: 'hotel', path: 'docs/tasks/hotel/README.md', status: 'wip', days: '10 дн' },
  { folder: 'india', path: 'docs/tasks/india/README.md', status: 'wip', days: '11 дн' },
  { folder: 'juliet', path: 'docs/tasks/juliet/README.md', status: 'active', days: '12 дн' },
  { folder: 'sierra', path: 'docs/tasks/sierra/README.md', status: 'wip', days: '13 дн' },
]

const rec = (type: string, status: string, dates: string[]): string =>
  front([`type: ${type}`, `status: ${status}`, ...dates, 'tags: [demo]'], '# Demo\n')

export const TASK_FILES: Record<string, Entry> = {
  'docs/tasks/README.md': '# The tasks index is a file, not a task folder\n',
  'docs/tasks/alpha/README.md': rec('task', 'wip', [`created: ${day(4)}`, `updated: ${day(1)}`]),
  // design.md is the only open record of its folder
  'docs/tasks/bravo/design.md': rec('feature', 'design', [`created: ${day(9)}`, `updated: ${day(3)}`]),
  'docs/tasks/bravo/README.md': rec('task', 'shipped', [`updated: ${day(0)}`]),
  // both open: README.md was updated last
  'docs/tasks/charlie/README.md': rec('task', 'active', [`updated: ${day(2)}`]),
  'docs/tasks/charlie/design.md': rec('feature', 'wip', [`updated: ${day(6)}`]),
  // both open: design.md was updated last
  'docs/tasks/delta/README.md': rec('task', 'owner-review', [`updated: ${day(8)}`]),
  'docs/tasks/delta/design.md': rec('feature', 'wip', [`updated: ${day(4)}`]),
  // both open and updated on the same day: design.md
  'docs/tasks/echo/README.md': rec('task', 'wip', [`updated: ${day(5)}`]),
  'docs/tasks/echo/design.md': rec('feature', 'wip', [`updated: ${day(5)}`]),
  // README.md open, design.md shipped (updated more recently, but it is not open)
  'docs/tasks/foxtrot/README.md': rec('task', 'wip', [`updated: ${day(7)}`]),
  'docs/tasks/foxtrot/design.md': rec('feature', 'shipped', [`updated: ${day(0)}`]),
  // a quoted status, a status with a trailing comment, a status in capitals
  'docs/tasks/golf/README.md': rec('task', '"owner-review"', [`updated: ${day(9)}`]),
  'docs/tasks/hotel/README.md': rec('task', 'wip   # still going', [`updated: ${day(10)}`]),
  'docs/tasks/india/README.md': rec('task', 'WIP', [`updated: ${day(11)}`]),
  // no updated key: created dates it; an updated that is not a date falls back the same way
  'docs/tasks/juliet/README.md': rec('task', 'active', [`created: ${day(12)}`]),
  'docs/tasks/sierra/README.md': rec('task', 'wip', ['updated: sometime soon', `created: ${day(13)}`]),
  // no dates at all: the file's modification time
  'docs/tasks/kilo/README.md': { text: rec('task', 'wip', []), mtimeMs: NOW - 2 * HOUR },
  // statuses outside the open four
  'docs/tasks/lima/README.md': rec('task', 'shipped', [`updated: ${day(1)}`]),
  'docs/tasks/mike/README.md': rec('task', 'paused', [`updated: ${day(1)}`]),
  'docs/tasks/november/README.md': rec('task', 'in-progress', [`updated: ${day(1)}`]),
  'docs/tasks/oscar/README.md': rec('task', 'done', [`updated: ${day(1)}`]),
  // not records
  'docs/tasks/papa/README.md': '# no frontmatter, so no status\n',
  'docs/tasks/quebec/notes.md': rec('task', 'wip', [`updated: ${day(1)}`]),
  'docs/tasks/_stale/README.md': rec('task', 'wip', [`updated: ${day(1)}`]),
  'docs/tasks/.hidden/README.md': rec('task', 'wip', [`updated: ${day(1)}`]),
}

/** The whole checkout: the two folders the mod reads, and a file it must not care about. */
export function checkout(): Record<string, Entry> {
  return {
    'CLAUDE.md': '# project\n',
    ...Object.fromEntries(Object.entries(FEEDBACK_FILES).map(([name, entry]) => [`docs/feedback/${name}`, entry])),
    ...TASK_FILES,
  }
}
