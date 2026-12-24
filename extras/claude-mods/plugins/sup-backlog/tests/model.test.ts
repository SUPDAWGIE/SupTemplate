// The pure half of the mod, on the temp-tree fixtures: the frontmatter rules, which task statuses
// are open, the ages, and the two texts a button submits. Expected values are written out here as
// literals; the fixtures hold the inputs only.
import { describe, expect, test } from 'claude-code/testing'

import {
  ADVICE_ROWS,
  COLLAPSED_ROWS,
  OPEN_STATUSES,
  adviceInput,
  adviceText,
  ageText,
  anchorNames,
  clip,
  feedbackRow,
  isReportName,
  isTaskFolder,
  newestFirst,
  parseDay,
  parseFrontmatter,
  rowDetail,
  sectionNotes,
  shownText,
  takeText,
  taskRow,
  visibleRows,
} from '../hooks/model'
import type { AnchorFile } from '../hooks/model'
import type { Listing, Row, Section, TaskRow } from '../types'
import {
  DAY,
  FB,
  FEEDBACK_FILES,
  FEEDBACK_OPEN_NEWEST_FIRST,
  HOUR,
  MIN,
  NOW,
  TASKS_OPEN_NEWEST_FIRST,
  TASK_FILES,
  day,
  front,
} from './fixtures'
import type { Entry } from './tree'

const textOf = (entry: Entry | undefined): string => (typeof entry === 'string' ? entry : (entry?.text ?? ''))
const mtimeOf = (entry: Entry | undefined): number => (typeof entry === 'string' || entry === undefined ? NOW : (entry.mtimeMs ?? NOW))
/** Local midnight of the calendar day `days` before NOW's day. */
const midnight = (days: number): number => new Date(2026, 9, 20 - days).getTime()

describe('frontmatter', () => {
  test('a block of top-level keys parses, in LF, CRLF and with a byte order mark', () => {
    const lf = parseFrontmatter('---\nstatus: wip\nupdated: 2026-10-19\n---\n# body\n')
    expect(lf?.get('status')).toBe('wip')
    expect(lf?.get('updated')).toBe('2026-10-19')
    expect(parseFrontmatter('---\r\nstatus: wip\r\nupdated: 2026-10-19\r\n---\r\n# body\r\n')?.get('status')).toBe('wip')
    expect(parseFrontmatter('\uFEFF---\nstatus: wip\n---\n')?.get('status')).toBe('wip')
  })

  test('values lose their quotes and their trailing comment, and an empty value is still a key', () => {
    const fm = parseFrontmatter(
      ['---', 'a: "owner-review"', "b: 'wip'", 'c: wip   # still going', 'd:', 'e: # nothing yet', 'f: x # y # z', 'g:2026-10-10', '---'].join('\n'),
    )
    expect(fm?.get('a')).toBe('owner-review')
    expect(fm?.get('b')).toBe('wip')
    expect(fm?.get('c')).toBe('wip')
    expect(fm?.get('d')).toBe('')
    expect(fm?.has('d')).toBe(true)
    expect(fm?.get('e')).toBe('')
    expect(fm?.get('f')).toBe('x')
    expect(fm?.get('g')).toBe('2026-10-10')
  })

  test('only top-level keys count: indented keys, list items, comments and the body are not the block', () => {
    const fm = parseFrontmatter(
      ['---', 'meta:', '  processed: 2026-10-01', '- processed: 2026-10-02', '# processed: 2026-10-03', 'tags: [a]', '---', 'processed: 2026-10-04'].join('\n'),
    )
    expect(fm?.get('tags')).toBe('[a]')
    expect(fm?.has('meta')).toBe(true)
    expect(fm?.has('processed')).toBe(false)
  })

  test('without a closing line, or without an opening one, there is no frontmatter', () => {
    expect(parseFrontmatter('---\nstatus: wip\n\n# never closed\n')).toBeNull()
    expect(parseFrontmatter('# title\n---\nstatus: wip\n---\n')).toBeNull()
    expect(parseFrontmatter('')).toBeNull()
    // control: the same keys inside a proper block do parse
    expect(parseFrontmatter('---\nstatus: wip\n---\n')?.get('status')).toBe('wip')
  })

  test('the first of two equal keys wins, and a key named like an object member is just a key', () => {
    const fm = parseFrontmatter('---\nstatus: wip\nstatus: shipped\nconstructor: x\n---\n')
    expect(fm?.get('status')).toBe('wip')
    expect(fm?.get('constructor')).toBe('x')
    expect(parseFrontmatter('---\nstatus: wip\n---\n')?.has('constructor')).toBe(false)
  })
})

describe('feedback reports: the frontmatter has no processed: line', () => {
  const rowOf = (name: string) => feedbackRow(name, textOf(FEEDBACK_FILES[name]), mtimeOf(FEEDBACK_FILES[name]))

  test('every report with a processed key is closed, with the key spelled as the real ones are', () => {
    for (const name of [FB.closedCrlf, FB.closedBom, FB.closedEmpty, FB.closedTight]) {
      expect(rowOf(name), name).toBeNull()
    }
    // controls: the same reports minus the stamp are open
    expect(feedbackRow('x.md', front(['date: 2026-10-01']), NOW)).not.toBeNull()
    expect(feedbackRow('x.md', front(['date: 2026-10-01', 'processed: 2026-10-02']), NOW)).toBeNull()
  })

  test('a report is open without the key, whatever else it says about processing', () => {
    for (const name of [FB.openWiki, FB.openDate, FB.noFrontmatter, FB.unclosed, FB.created, FB.bodyMention, FB.nested, FB.commented, FB.noDate]) {
      expect(rowOf(name), name).not.toBeNull()
    }
  })

  test('the open reports are named by path and dated by name, then date keys, then modification time', () => {
    const age = (name: string) => {
      const row = rowOf(name)
      return row === null ? null : ageText(row.at, row.isDay, NOW)
    }
    expect(rowOf(FB.openWiki)?.path).toBe(`docs/feedback/${FB.openWiki}`)
    expect(rowOf(FB.openWiki)?.label).toBe(FB.openWiki)
    expect(age(FB.openWiki)).toBe('сьогодні')
    expect(age(FB.openDate)).toBe('2 дн')
    expect(age(FB.noFrontmatter)).toBe('4 дн')
    expect(age(FB.created)).toBe('6 дн')
    expect(age(FB.noDate)).toBe('30 хв')
    expect(rowOf(FB.created)?.isDay).toBe(true)
    expect(rowOf(FB.noDate)?.isDay).toBe(false)
  })

  test('a file name, not a path, decides what is a report', () => {
    expect(isReportName('2026-10-16-slow-search.md')).toBe(true)
    expect(isReportName('README.md')).toBe(false)
    expect(isReportName('readme.md')).toBe(false)
    expect(isReportName('notes.txt')).toBe(false)
    expect(isReportName('.hidden.md')).toBe(false)
  })
})

describe('task records: the status is wip, active, design or owner-review', () => {
  const anchors = (folder: string): AnchorFile[] =>
    ['design.md', 'README.md']
      .map(name => ({ name, entry: TASK_FILES[`docs/tasks/${folder}/${name}`] }))
      .filter(one => one.entry !== undefined)
      .map(one => ({ name: one.name, text: textOf(one.entry), mtimeMs: mtimeOf(one.entry) }))

  test('the open four, and nothing else the checkout uses', () => {
    expect([...OPEN_STATUSES]).toEqual(['wip', 'active', 'design', 'owner-review'])
    const status = (value: string) => taskRow('t', [{ name: 'README.md', text: front([`status: ${value}`, 'updated: 2026-10-19']), mtimeMs: NOW }])?.status ?? null
    for (const open of ['wip', 'active', 'design', 'owner-review']) expect(status(open), open).toBe(open)
    // statuses in use that are not open: shipped work, parked work, and the loose words
    for (const closed of ['shipped', 'paused', 'archived', 'evergreen', 'done', 'complete', 'in-progress', 'investigating', 'approved', 'awaiting-owner-review', 'wip-ish', '']) {
      expect(status(closed), closed).toBeNull()
    }
  })

  test('a quoted status, one with a comment and one in capitals still count', () => {
    for (const folder of ['golf', 'hotel', 'india']) {
      const found = TASKS_OPEN_NEWEST_FIRST.find(one => one.folder === folder)
      expect(taskRow(folder, anchors(folder))?.status, folder).toBe(found?.status)
    }
  })

  test('each folder is one row: the record updated last, design.md on a tie, and only an open one', () => {
    for (const expected of TASKS_OPEN_NEWEST_FIRST) {
      const row = taskRow(expected.folder, anchors(expected.folder))
      expect(row?.path, expected.folder).toBe(expected.path)
      expect(row?.status, expected.folder).toBe(expected.status)
      expect(row?.label, expected.folder).toBe(expected.folder)
      expect(row === null ? null : ageText(row.at, row.isDay, NOW), expected.folder).toBe(expected.days)
    }
    // the choice does not depend on which file was read first
    expect(taskRow('echo', anchors('echo').reverse())?.path).toBe('docs/tasks/echo/design.md')
    expect(taskRow('charlie', anchors('charlie').reverse())?.path).toBe('docs/tasks/charlie/README.md')
  })

  test('shipped, paused, loosely worded, bare and frontmatter-less records are not rows', () => {
    // control: the scan finds the open ones before it is trusted to find nothing in the rest
    expect(taskRow('alpha', anchors('alpha'))).not.toBeNull()
    for (const folder of ['lima', 'mike', 'november', 'oscar', 'papa', 'quebec']) {
      expect(taskRow(folder, anchors(folder)), folder).toBeNull()
    }
  })

  test('a record is dated by updated, then created, then modification time', () => {
    const age = (folder: string) => {
      const row = taskRow(folder, anchors(folder))
      return row === null ? null : ageText(row.at, row.isDay, NOW)
    }
    expect(age('alpha')).toBe('вчора') // updated wins over its older created
    expect(age('juliet')).toBe('12 дн') // created only
    expect(age('sierra')).toBe('13 дн') // an updated that is no date falls back to created
    expect(age('kilo')).toBe('2 год') // no date at all: the file's own time
  })

  test('folders and anchors are picked by name: no hidden folders, no files, design.md read before README.md', () => {
    expect(isTaskFolder('alpha', 'dir')).toBe(true)
    expect(isTaskFolder('_archive', 'dir')).toBe(false)
    expect(isTaskFolder('.hidden', 'dir')).toBe(false)
    expect(isTaskFolder('README.md', 'file')).toBe(false)
    expect(anchorNames([{ name: 'README.md', kind: 'file', mtimeMs: 1 }, { name: 'design.md', kind: 'file', mtimeMs: 1 }, { name: 'x.md', kind: 'file', mtimeMs: 1 }])).toEqual(['design.md', 'README.md'])
    expect(anchorNames([{ name: 'README.md', kind: 'dir', mtimeMs: 0 }])).toEqual([])
  })
})

describe('dates and ages', () => {
  test('a calendar date is aged in whole days: today, yesterday, then the count', () => {
    expect(ageText(midnight(0), true, NOW)).toBe('сьогодні')
    expect(ageText(midnight(1), true, NOW)).toBe('вчора')
    expect(ageText(midnight(2), true, NOW)).toBe('2 дн')
    expect(ageText(midnight(30), true, NOW)).toBe('30 дн')
    expect(ageText(midnight(-3), true, NOW)).toBe('сьогодні') // a date ahead of the clock is not a negative age
    // the day counts from the calendar, not from 24-hour blocks: 00:30 today is still today at 23:30
    expect(ageText(midnight(0), true, new Date(2026, 9, 20, 23, 30).getTime())).toBe('сьогодні')
    expect(ageText(midnight(0), true, new Date(2026, 9, 21, 0, 30).getTime())).toBe('вчора')
    // even for a date that carries a time: 23:00 yesterday is two hours old and already "вчора"
    expect(ageText(new Date(2026, 9, 19, 23, 0).getTime(), true, new Date(2026, 9, 20, 1, 0).getTime())).toBe('вчора')
  })

  test('an instant is aged to the minute, hour or day it is old', () => {
    expect(ageText(NOW - 20_000, false, NOW)).toBe('щойно')
    expect(ageText(NOW - 5 * MIN, false, NOW)).toBe('5 хв')
    expect(ageText(NOW - 59 * MIN - 30_000, false, NOW)).toBe('59 хв')
    expect(ageText(NOW - 3 * HOUR - 20 * MIN, false, NOW)).toBe('3 год')
    expect(ageText(NOW - 26 * HOUR, false, NOW)).toBe('1 дн')
    expect(ageText(NOW - 5 * DAY, false, NOW)).toBe('5 дн')
    expect(ageText(NOW + HOUR, false, NOW)).toBe('щойно')
    expect(ageText(null, false, NOW)).toBe('—')
    expect(ageText(null, true, NOW)).toBe('—')
  })

  test('a date is read from the start of a name or a value, and an impossible one is refused', () => {
    expect(parseDay('2026-10-16-slow-search.md')).toBe(new Date(2026, 9, 16).getTime())
    expect(parseDay('2026-10-16')).toBe(new Date(2026, 9, 16).getTime())
    expect(parseDay('2026-10-16T12:30:00Z')).toBe(new Date(2026, 9, 16).getTime())
    expect(parseDay('2026-02-30')).toBeNull()
    expect(parseDay('2026-13-01')).toBeNull()
    expect(parseDay('sometime soon')).toBeNull()
    expect(parseDay('12026-10-16')).toBeNull()
    expect(parseDay('')).toBeNull()
  })

})

describe('order and size', () => {
  const row = (label: string, at: number | null) => ({ path: `p/${label}`, label, at, isDay: false })

  test('newest first, a row without a date last, equal dates by name', () => {
    const rows = [row('b', 5), row('none', null), row('c', 9), row('a', 5), row('z', 1)]
    expect(newestFirst(rows).map(one => one.label)).toEqual(['c', 'a', 'b', 'z', 'none'])
    expect(rows.map(one => one.label)).toEqual(['b', 'none', 'c', 'a', 'z']) // the input is left alone
  })

  test('a section shows its first rows until it is expanded', () => {
    expect(COLLAPSED_ROWS).toBe(8)
    const rows = Array.from({ length: 11 }, (_, i) => i)
    expect(visibleRows(rows, false)).toEqual({ shown: rows.slice(0, 8), hidden: 3 })
    expect(visibleRows(rows, true)).toEqual({ shown: rows, hidden: 0 })
    expect(visibleRows(rows.slice(0, 8), false)).toEqual({ shown: rows.slice(0, 8), hidden: 0 })
    expect(visibleRows([], false)).toEqual({ shown: [], hidden: 0 })
    expect(shownText(8, 11)).toBe('показано 8 з 11')
  })

  test('an error message is one short line', () => {
    expect(clip('ENOENT:\n  no such   file')).toBe('ENOENT: no such file')
    expect(clip('x'.repeat(500)).length).toBe(200)
    expect(clip('x'.repeat(500)).endsWith('…')).toBe(true)
  })
})

describe('what the pane says besides the rows', () => {
  const listing = (over: Partial<Listing<Row>> = {}): Listing<Row> => ({ rows: [], hasFolder: true, unreadable: [], ...over })
  const aRow: Row = { path: 'p', label: 'l', at: null, isDay: false }

  test('a missing folder, an empty one and unreadable entries each get their line', () => {
    expect(sectionNotes('feedback', listing({ hasFolder: false })).map(line => line.text)).toEqual([
      'Теки docs/feedback немає (сесію відкрито не в корені проєкту?)',
    ])
    expect(sectionNotes('tasks', listing({ hasFolder: false })).map(line => line.text)).toEqual([
      'Теки docs/tasks немає (сесію відкрито не в корені проєкту?)',
    ])
    expect(sectionNotes('feedback', listing()).map(line => line.text)).toEqual(['Необроблених звітів немає'])
    expect(sectionNotes('tasks', listing()).map(line => line.text)).toEqual(['Задач у роботі немає'])
    const unreadable = sectionNotes('feedback', listing({ unreadable: ['a.md', 'b.md', 'c.md', 'd.md'] }))
    expect(unreadable.map(line => line.text)).toEqual(['Необроблених звітів немає', 'не вдалося прочитати (4): a.md, b.md, c.md, …'])
    expect(unreadable.map(line => line.tone)).toEqual(['dim', 'warn'])
  })

  test('with rows there is no empty line; unreadable entries are still named', () => {
    expect(sectionNotes('feedback', listing({ rows: [aRow] }))).toEqual([])
    expect(sectionNotes('feedback', listing({ rows: [aRow], unreadable: ['x.md'] })).map(line => line.text)).toEqual([
      'не вдалося прочитати (1): x.md',
    ])
  })

  test('the detail after a row is its age, with the status in front', () => {
    const base: Row = { path: 'p', label: 'l', at: NOW - 3 * DAY, isDay: false }
    const task: TaskRow = { ...base, status: 'owner-review' }
    expect(rowDetail('feedback', base, NOW)).toBe('3 дн')
    expect(rowDetail('tasks', task, NOW)).toBe('owner-review · 3 дн')
    expect(rowDetail('feedback', { ...base, at: null }, NOW)).toBe('—')
  })
})

describe('the two texts a button submits', () => {
  test('"Взяти" submits the owner\'s own words and the repo-relative path', () => {
    expect(takeText('docs/feedback/2026-10-16-slow-search.md')).toBe('Візьми в роботу: docs/feedback/2026-10-16-slow-search.md')
    expect(takeText('docs/tasks/alpha/design.md')).toBe('Візьми в роботу: docs/tasks/alpha/design.md')
  })

  const ask =
    'Порадь, що з відкритого взяти першим: вибери з цього списку три найкорисніші пункти й поясни простими словами, ' +
    'чому саме вони (без жаргону, одним реченням на пункт). Це список із панелі «Що відкрито», найновіші першими.'

  const small = {
    feedback: {
      rows: [
        { path: 'docs/feedback/2026-10-19-a.md', label: '2026-10-19-a.md', at: midnight(1), isDay: true },
        { path: 'docs/feedback/2026-10-10-b.md', label: '2026-10-10-b.md', at: midnight(10), isDay: true },
      ],
      hasFolder: true,
      unreadable: [],
    },
    tasks: { rows: [], hasFolder: true, unreadable: [] },
  }

  test('"Порадь" asks for three items in plain words and lists every section with its count', () => {
    expect(adviceText(small, {}, NOW)).toBe(
      [
        ask,
        '',
        'Звіти без обробки (2):',
        '- docs/feedback/2026-10-19-a.md · вчора',
        '- docs/feedback/2026-10-10-b.md · 10 дн',
        '',
        'Задачі в роботі: немає',
      ].join('\n'),
    )
  })

  test('a long section is cut to the first ten rows and says how many it left out', () => {
    expect(ADVICE_ROWS).toBe(10)
    const rows = Array.from({ length: 13 }, (_, i) => ({
      path: `docs/tasks/t${i}/README.md`,
      label: `t${i}`,
      at: midnight(i),
      isDay: true,
      status: 'wip',
    }))
    const lines = adviceText({ ...small, tasks: { rows, hasFolder: true, unreadable: [] } }, {}, NOW).split('\n')
    const start = lines.indexOf('Задачі в роботі (13):')
    expect(lines.slice(start + 1, start + 11)).toEqual(rows.slice(0, 10).map((one, i) => `- ${one.path} · wip · ${i === 0 ? 'сьогодні' : i === 1 ? 'вчора' : `${i} дн`}`))
    expect(lines[start + 11]).toBe('- ще не показано: 3')
    expect(lines.length).toBe(start + 12)
  })

  test('a section that could not be read, or has not been, is named as such instead of listed', () => {
    const text = adviceText({ feedback: null, tasks: null }, { feedback: 'EIO: i/o error', tasks: 'не відповів' }, NOW)
    expect(text).toContain('Звіти без обробки: не вдалося прочитати (EIO: i/o error)')
    expect(text).toContain('Задачі в роботі: не вдалося прочитати (не відповів)')
    const mixed = adviceText({ ...small, tasks: null }, { tasks: 'не відповів' }, NOW)
    expect(mixed).toContain('Звіти без обробки (2):')
    const unread = adviceText({ feedback: null, tasks: null }, {}, NOW)
    expect(unread).toContain('Звіти без обробки: ще не прочитано')
  })
})

describe('what "Порадь" can do with the pane as it stands', () => {
  const blank = { data: null, error: null, at: null, isLoading: false }
  const read = <R extends Row>(rows: R[], error: string | null = null): Section<Listing<R>> => ({
    data: { rows, hasFolder: true, unreadable: [] },
    error,
    at: NOW,
    isLoading: false,
  })
  const failed = (error: string) => ({ data: null, error, at: null, isLoading: false })
  const oneRow: Row = { path: 'docs/feedback/a.md', label: 'a.md', at: NOW - DAY, isDay: false }

  test('before any read has landed it asks for a moment, and it is no error', () => {
    expect(adviceInput({ feedback: blank, tasks: blank })).toEqual({
      note: 'Список ще читається: спробуй за мить',
      isError: false,
    })
  })

  test('when every read failed it says so, as an error', () => {
    expect(adviceInput({ feedback: failed('EIO'), tasks: failed('EIO') })).toEqual({
      note: 'Нічого радити: список не вдалося прочитати',
      isError: true,
    })
  })

  test('when everything that was read is closed it says nothing is open', () => {
    expect(adviceInput({ feedback: read([]), tasks: read([]) })).toEqual({
      note: 'Нічого радити: відкритого немає',
      isError: false,
    })
    // a section that has not landed does not make up for the ones that are empty
    for (const tasks of [blank, failed('EIO')]) {
      expect(adviceInput({ feedback: read([]), tasks })).toEqual({
        note: 'Нічого радити: відкритого немає',
        isError: false,
      })
    }
  })

  test('otherwise it hands over the listings, with the error of each section that has none', () => {
    const asked = adviceInput({ feedback: read([oneRow]), tasks: failed('EIO: busy') })
    expect(asked.note).toBeUndefined()
    expect(asked.lists?.feedback?.rows).toEqual([oneRow])
    expect(asked.lists?.tasks).toBeNull()
    expect(asked.errors).toEqual({ tasks: 'EIO: busy' })
    // one that has not been read yet has no rows and no error
    const early = adviceInput({ feedback: read([oneRow]), tasks: blank })
    expect(early.lists?.tasks).toBeNull()
    expect(early.errors).toEqual({})
    // a section with rows and a newer error keeps its rows and is not reported as failed
    const stale = adviceInput({ feedback: read([oneRow], 'EIO'), tasks: read([]) })
    expect(stale.lists?.feedback?.rows).toEqual([oneRow])
    expect(stale.errors).toEqual({})
  })
})

describe('the fixtures as the checkout would present them', () => {
  test('the open reports sort newest first and the open count is the one the folder rules give', () => {
    const rows = Object.entries(FEEDBACK_FILES)
      .filter(([name]) => isReportName(name))
      .flatMap(([name, entry]) => {
        const one = feedbackRow(name, textOf(entry), mtimeOf(entry))
        return one === null ? [] : [one]
      })
    expect(newestFirst(rows).map(one => one.label)).toEqual(FEEDBACK_OPEN_NEWEST_FIRST)
    expect(rows.length).toBe(9)
    // a path is repo-relative with forward slashes
    expect(rows.every(one => one.path.startsWith('docs/feedback/') && !one.path.includes('\\'))).toBe(true)
    expect(day(0)).toBe('2026-10-20')
  })
})
