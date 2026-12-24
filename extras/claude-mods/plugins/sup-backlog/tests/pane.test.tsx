// The hooks half of the mod, through the engine: /sup-backlog opens and closes the pane, the pane reads
// the two folders on open and on Оновити only, draws the rows with their ages, and its buttons
// submit the owner's words. The world beneath the plugin (session, pane host, clock, prompt queue)
// is answered here; the files are the temp tree of tests/fixtures.ts, served by tests/tree.ts,
// which also refuses every write and every process so a read-only mod can be proved read-only.
import type { On } from 'claude-code'
import type { Engine, MockClock } from 'claude-code/testing'
import { describe, expect, mock, test } from 'claude-code/testing'

import { FB, FEEDBACK_OPEN_NEWEST_FIRST, NOW, ROOT, TASKS_OPEN_NEWEST_FIRST, checkout } from './fixtures'
import { makeTree, serve } from './tree'
import type { Entry, Traffic, Tree } from './tree'

const PLUGIN = 'sup-backlog'
const PANE = 'sup-backlog'
const SURFACES = ['terminal', 'desktop'] as const
const PANE_PROPS = {
  title: 'Що відкрито',
  isFocused: false,
  bodyColumns: 72,
  placement: 'dock',
  scroll: { offset: 0, bodyRows: 80 },
  view: {},
} as const
const ASK_START = 'Порадь, що з відкритого взяти першим: вибери з цього списку три найкорисніші пункти'
const SECOND = 1_000

type World = {
  /** Every slash command a plugin registered, by name. */
  registered: string[]
  tree: Tree
  traffic: Traffic
  clock: MockClock
  panes: Map<string, string>
  submits: { text: string; asUser: boolean; plugin: string }[]
  /** A submit the queue turns away with a reason, as a hook above does: the call resolves with it. */
  refuse: (text: string) => string | undefined
}

function world(on: On, options: { files?: Record<string, Entry>; dirs?: string[] } = {}): World {
  const clock = mock.clock(on, { now: NOW })
  const tree = makeTree(ROOT, options.files ?? checkout(), NOW, options.dirs ?? [])
  const w: World = {
    registered: [],
    tree,
    traffic: serve(on, tree),
    clock,
    panes: new Map(),
    submits: [],
    refuse: () => undefined,
  }
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.end', (_$, e) => ({ sessionId: e.sessionId }))
  on('session.root', () => ({ value: ROOT }))
  on('session.cwd', () => ({ value: ROOT }))
  on('command.register', (_$, e) => {
    w.registered.push(e.name)
    return { value: { command: e.name } }
  })
  on('ui.open', (_$, e) => {
    w.panes.set(e.id, e.title ?? e.id)
    return { value: { isPlaced: true } }
  })
  on('ui.close', (_$, e) => {
    w.panes.delete(e.id)
    return { value: undefined }
  })
  on('ui.panes', () => ({
    value: [...w.panes].map(([id, title]) => ({ id, title, isShown: true, isFocused: false, isPlaced: true })),
  }))
  on('prompt.submit', (_$, e) => {
    const drop = w.refuse(e.text)
    if (drop !== undefined) return { drop }
    const origin = e.origin
    w.submits.push({
      text: e.text,
      asUser: origin.kind === 'plugin' && origin.asUser === true,
      plugin: origin.kind === 'plugin' ? origin.name : origin.kind,
    })
    return { text: e.text }
  })
  return w
}

const backlog = ($: Engine) =>
  $.command.run({ command: 'sup-backlog', args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 200 } })

async function start($: Engine) {
  await $.session.start({ cwd: ROOT, surface: 'desktop', isInteractive: true })
}

const mount = ($: Engine, surface: (typeof SURFACES)[number]) =>
  $.ui.mount({ plugin: PLUGIN, surface, component: 'Pane', requestId: PANE, props: PANE_PROPS })

/** How many times the feedback folder was listed: one per scan. */
const scans = (w: World): number => w.traffic.lists.filter(path => path === 'docs/feedback').length

/** /sup-backlog, then the timer that reads the folders. */
async function open($: Engine, w: World) {
  await start($)
  await backlog($)
  await w.clock.advance(1)
}

describe('the /sup-backlog pane', () => {
  test('the command is /sup-backlog alone: registered under that name, and the name without sup- answers nothing', async ($, on) => {
    const w = world(on)
    await start($)
    expect(w.registered).toEqual(['sup-backlog'])
    const bare = { command: 'sup-backlog'.replace(/^sup-/, ''), args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 200 } } as const
    await expect($.command.run(bare)).rejects.toThrow('command.run')
    await w.clock.advance(1)
    expect(w.panes.size).toBe(0)
    expect(w.traffic.lists).toHaveLength(0)
  })

  test('opens on /sup-backlog, reads the folders after the command returns, and draws the two sections', async ($, on) => {
    const w = world(on)
    await start($)
    const opened = await backlog($)
    expect(w.panes.get(PANE)).toBe('Що відкрито')
    expect(opened.text).toContain('відкрито')
    expect(w.traffic.lists).toHaveLength(0)
    await w.clock.advance(1)
    expect(scans(w)).toBe(1)
    for (const surface of SURFACES) {
      const ui = await mount($, surface)
      for (const title of ['Звіти без обробки (9)', 'Задачі в роботі (12)']) {
        expect(await ui.find({ type: 'Text', text: title }), `${surface}: ${title}`).toBeDefined()
      }
      expect(await ui.findAll({ type: 'Text', text: /^о \d\d:\d\d:\d\d$/ }), surface).toHaveLength(2)
      expect(await ui.find({ type: 'Button', key: 'refresh' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Button', key: 'advise' }), surface).toBeDefined()
      await ui.unmount()
    }
  })

  test('each section lists its first eight rows newest first, each with "Взяти" and its age', async ($, on) => {
    const w = world(on)
    await open($, w)
    for (const surface of SURFACES) {
      const ui = await mount($, surface)
      const takes = async (prefix: string) =>
        (await ui.findAll({ type: 'Button' })).map(button => button.key ?? '').filter(key => key.startsWith(`take:${prefix}`))
      expect(await takes('docs/feedback/'), surface).toEqual(FEEDBACK_OPEN_NEWEST_FIRST.slice(0, 8).map(name => `take:docs/feedback/${name}`))
      expect(await takes('docs/tasks/'), surface).toEqual(TASKS_OPEN_NEWEST_FIRST.slice(0, 8).map(one => `take:${one.path}`))
      const take = await ui.find({ type: 'Button', key: 'take:docs/tasks/kilo/README.md' })
      expect(take?.text, surface).toBe('Взяти')
      expect(await ui.find({ type: 'Text', text: /^kilo$/ }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'wip · 2 год' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'design · 3 дн' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '30 хв' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'сьогодні' }), surface).toBeDefined()
      await ui.unmount()
    }
  })

  test('it only reads: no file is written and no process is run, whatever is pressed', async ($, on) => {
    const w = world(on)
    await open($, w)
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'refresh' })
    await w.clock.advance(1)
    await ui.press({ key: 'advise' })
    await w.clock.advance(1)
    await ui.press({ key: 'take:docs/tasks/kilo/README.md' })
    await w.clock.advance(1)
    await ui.press({ key: 'more:tasks' })
    expect(w.traffic.writes).toEqual([])
    expect(w.traffic.processes).toEqual([])
    expect(scans(w)).toBe(2)
    await ui.unmount()
  })

  test('the folders are read on open and on Оновити only: no timer, nothing while closed', async ($, on) => {
    const w = world(on)
    await open($, w)
    expect(scans(w)).toBe(1)
    await w.clock.advance(10 * 60 * SECOND)
    expect(scans(w)).toBe(1)
    const ui = await mount($, 'terminal')
    await ui.press({ key: 'refresh' })
    await w.clock.advance(1)
    expect(scans(w)).toBe(2)
    await ui.unmount()
    const closed = await backlog($)
    expect(closed.text).toBe('Панель «Що відкрито» закрито. Відкрити знову: /sup-backlog')
    expect(w.panes.has(PANE)).toBe(false)
    await w.clock.advance(10 * 60 * SECOND)
    expect(scans(w)).toBe(2)
    await backlog($)
    await w.clock.advance(1)
    expect(scans(w)).toBe(3)
  })

  test('two presses of Оновити before the read lands make one read', async ($, on) => {
    const w = world(on)
    await open($, w)
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'refresh' })
    await ui.press({ key: 'refresh' })
    await w.clock.advance(1)
    expect(scans(w)).toBe(2)
    await ui.unmount()
  })

  test('each task folder is listed once and each report read once per scan', async ($, on) => {
    const w = world(on)
    await open($, w)
    const lists = w.traffic.lists
    expect(lists.filter(path => path === 'docs/tasks/alpha')).toHaveLength(1)
    // folders the rules skip are never entered
    expect(lists.some(path => path.includes('_stale') || path.includes('.hidden'))).toBe(false)
    expect(w.traffic.reads.filter(path => path === `docs/feedback/${FB.openWiki}`)).toHaveLength(1)
    // README.md and the non-markdown file are never read
    expect(w.traffic.reads).not.toContain('docs/feedback/README.md')
    expect(w.traffic.reads).not.toContain('docs/feedback/notes.txt')
  })
})

describe('"Взяти" and "Порадь"', () => {
  test('"Взяти" submits the owner\'s own words with the row\'s path, on every surface', async ($, on) => {
    const w = world(on)
    await open($, w)
    const first = `docs/feedback/${FEEDBACK_OPEN_NEWEST_FIRST[1]}`
    const design = 'docs/tasks/bravo/design.md'
    const task = 'docs/tasks/alpha/README.md'
    const picks = [
      ['terminal', first],
      ['desktop', design],
      ['terminal', task],
    ] as const
    for (const [surface, path] of picks) {
      const ui = await mount($, surface)
      await ui.press({ key: `take:${path}` })
      await w.clock.advance(1)
      await ui.unmount()
      await w.clock.advance(20 * SECOND)
    }
    expect(w.submits).toEqual([
      { text: `Візьми в роботу: ${first}`, asUser: true, plugin: PLUGIN },
      { text: `Візьми в роботу: ${design}`, asUser: true, plugin: PLUGIN },
      { text: `Візьми в роботу: ${task}`, asUser: true, plugin: PLUGIN },
    ])
  })

  test('the submit waits for the timer, not the press, and a second press at once is not sent twice', async ($, on) => {
    const w = world(on)
    await open($, w)
    const ui = await mount($, 'desktop')
    const key = 'take:docs/tasks/kilo/README.md'
    await ui.press({ key })
    await ui.press({ key })
    await w.clock.advance(1)
    expect(w.submits.map(one => one.text)).toEqual(['Візьми в роботу: docs/tasks/kilo/README.md'])
    expect(await ui.find({ type: 'Text', text: /^Вже надіслано: Візьми в роботу: docs\/tasks\/kilo\/README\.md$/ })).toBeDefined()
    await w.clock.advance(11 * SECOND)
    await ui.press({ key })
    await w.clock.advance(1)
    expect(w.submits).toHaveLength(2)
    expect(await ui.find({ type: 'Text', text: /^Надіслано: Візьми в роботу: docs\/tasks\/kilo\/README\.md$/ })).toBeDefined()
    await ui.unmount()
  })

  test('the pane says what was sent until the next read', async ($, on) => {
    const w = world(on)
    await open($, w)
    const ui = await mount($, 'terminal')
    expect(await ui.find({ type: 'Text', text: /^Надіслано/ })).toBeUndefined()
    await ui.press({ key: 'take:docs/tasks/alpha/README.md' })
    await w.clock.advance(1)
    expect(await ui.find({ type: 'Text', text: 'Надіслано: Візьми в роботу: docs/tasks/alpha/README.md' })).toBeDefined()
    await ui.press({ key: 'refresh' })
    await w.clock.advance(1)
    expect(await ui.find({ type: 'Text', text: /^(Вже )?[Нн]адіслано/ })).toBeUndefined()
    await ui.unmount()
  })

  test('a prompt the queue refuses is reported, not shown as sent', async ($, on) => {
    const w = world(on)
    w.refuse = () => 'the session is closing'
    await open($, w)
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'take:docs/tasks/alpha/README.md' })
    await w.clock.advance(1)
    expect(w.submits).toEqual([])
    expect(await ui.find({ type: 'Text', text: 'Не вдалося надіслати: the session is closing' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^Надіслано/ })).toBeUndefined()
    await ui.unmount()
  })

  test('a refused prompt does not count as sent, so the same button may be pressed again at once', async ($, on) => {
    const w = world(on)
    w.refuse = () => 'the prompt queue is full'
    await open($, w)
    const ui = await mount($, 'terminal')
    const key = 'take:docs/tasks/alpha/README.md'
    await ui.press({ key })
    await w.clock.advance(1)
    expect(w.submits).toEqual([])
    expect(await ui.find({ type: 'Text', text: 'Не вдалося надіслати: the prompt queue is full' })).toBeDefined()
    w.refuse = () => undefined
    await ui.press({ key })
    await w.clock.advance(1)
    expect(w.submits.map(one => one.text)).toEqual(['Візьми в роботу: docs/tasks/alpha/README.md'])
    expect(await ui.find({ type: 'Text', text: /^Не вдалося надіслати/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'Надіслано: Візьми в роботу: docs/tasks/alpha/README.md' })).toBeDefined()
    await ui.unmount()
  })

  test('"Порадь" asks for the three most useful items in plain words and lists what is open', async ($, on) => {
    const w = world(on)
    await open($, w)
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'advise' })
    await w.clock.advance(1)
    expect(w.submits).toHaveLength(1)
    const sent = w.submits[0]
    expect(sent?.asUser).toBe(true)
    expect(sent?.plugin).toBe(PLUGIN)
    const lines = (sent?.text ?? '').split('\n')
    expect(lines[0]?.startsWith(ASK_START)).toBe(true)
    expect(lines[0]).toContain('поясни простими словами')
    expect(lines).toContain('Звіти без обробки (9):')
    expect(lines).toContain('Задачі в роботі (12):')
    expect(lines).toContain(`- docs/feedback/${FB.noDate} · 30 хв`)
    expect(lines).toContain('- docs/tasks/bravo/design.md · design · 3 дн')
    // twelve tasks, ten listed, the other two counted
    expect(lines).toContain('- ще не показано: 2')
    expect(lines.filter(line => line.startsWith('- docs/tasks/'))).toHaveLength(10)
    expect(await ui.find({ type: 'Text', text: /^Надіслано: «Порадь»/ })).toBeDefined()
    await ui.unmount()
  })

  test('"Порадь" with nothing open, or before the first read, sends nothing and says why', async ($, on) => {
    const closedOnly: Record<string, Entry> = {
      'docs/feedback/2026-10-01-closed.md': '---\ndate: 2026-10-01\nprocessed: 2026-10-02\n---\n',
      'docs/tasks/done-one/README.md': '---\nstatus: shipped\nupdated: 2026-10-01\n---\n',
    }
    const w = world(on, { files: closedOnly, dirs: [] })
    await start($)
    await backlog($)
    const ui = await mount($, 'desktop')
    // the read has not landed yet: the timer that starts it has not fired
    await ui.press({ key: 'advise' })
    expect(w.submits).toEqual([])
    expect(await ui.find({ type: 'Text', text: 'Список ще читається: спробуй за мить' })).toBeDefined()
    await w.clock.advance(1)
    expect(w.submits).toEqual([])
    // the read landed and found everything closed
    await ui.press({ key: 'advise' })
    await w.clock.advance(1)
    expect(w.submits).toEqual([])
    expect(await ui.find({ type: 'Text', text: 'Нічого радити: відкритого немає' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'Необроблених звітів немає' })).toBeDefined()
    await ui.unmount()
  })
})

describe('a section that cannot be read, and a folder that is no project root', () => {
  test('a folder that fails to list shows its error in its own section, the others still draw', async ($, on) => {
    const w = world(on)
    w.traffic.failing.add('docs/tasks')
    await open($, w)
    for (const surface of SURFACES) {
      const ui = await mount($, surface)
      expect(await ui.find({ type: 'Text', text: /^помилка: \$\.fs\.list: EIO: i\/o error, scandir/ }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Звіти без обробки (9)' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /^Задачі в роботі/ }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Задачі в роботі (12)' }), surface).toBeUndefined()
      await ui.unmount()
    }
  })

  test('an error keeps the last good rows below it', async ($, on) => {
    const w = world(on)
    await open($, w)
    w.traffic.failing.add('docs/tasks')
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'refresh' })
    await w.clock.advance(1)
    expect(await ui.find({ type: 'Text', text: /^помилка: \$\.fs\.list: EIO.*\(нижче дані о \d\d:\d\d:\d\d\)$/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'Задачі в роботі (12)' })).toBeDefined()
    expect(await ui.find({ type: 'Button', key: 'take:docs/tasks/kilo/README.md' })).toBeDefined()
    await ui.unmount()
  })

  test('one unreadable report or record is named and left out, the rest are listed', async ($, on) => {
    const w = world(on)
    w.traffic.failing.add(`docs/feedback/${FB.openDate}`)
    w.traffic.failing.add('docs/tasks/alpha/README.md')
    await open($, w)
    const ui = await mount($, 'terminal')
    expect(await ui.find({ type: 'Text', text: 'Звіти без обробки (8)' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: `не вдалося прочитати (1): ${FB.openDate}` })).toBeDefined()
    expect(await ui.find({ type: 'Button', key: `take:docs/feedback/${FB.openDate}` })).toBeUndefined()
    // a task folder is named the same way
    expect(await ui.find({ type: 'Text', text: 'не вдалося прочитати (1): alpha' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'Задачі в роботі (11)' })).toBeDefined()
    await ui.unmount()
  })

  test('"Порадь" after every read failed sends nothing and says the list could not be read', async ($, on) => {
    const w = world(on)
    for (const dir of ['docs/feedback', 'docs/tasks']) w.traffic.failing.add(dir)
    await open($, w)
    const ui = await mount($, 'desktop')
    await ui.press({ key: 'advise' })
    await w.clock.advance(1)
    expect(w.submits).toEqual([])
    expect(await ui.find({ type: 'Text', text: 'Нічого радити: список не вдалося прочитати' })).toBeDefined()
    await ui.unmount()
  })

  test('outside a project root every section says its folder is missing and nothing is listed', async ($, on) => {
    const w = world(on, { files: { 'package.json': '{}' }, dirs: [] })
    await open($, w)
    expect(w.traffic.lists).toEqual([])
    for (const surface of SURFACES) {
      const ui = await mount($, surface)
      expect(await ui.find({ type: 'Text', text: 'Теки docs/feedback немає (сесію відкрито не в корені проєкту?)' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Теки docs/tasks немає (сесію відкрито не в корені проєкту?)' }), surface).toBeDefined()
      expect(await ui.findAll({ type: 'Button' }), surface).toHaveLength(2)
      await ui.unmount()
    }
  })

  test('empty folders say that nothing is open', async ($, on) => {
    const w = world(on, { files: {}, dirs: ['docs/feedback', 'docs/tasks'] })
    await open($, w)
    const ui = await mount($, 'desktop')
    expect(await ui.find({ type: 'Text', text: 'Необроблених звітів немає' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'Задач у роботі немає' })).toBeDefined()
    await ui.unmount()
  })
})

describe('long sections and reloads', () => {
  test('a section with more than eight rows shows eight, says so, and Усі / Менше toggles it', async ($, on) => {
    const w = world(on)
    await open($, w)
    for (const surface of SURFACES) {
      const ui = await mount($, surface)
      const tasks = async () => (await ui.findAll({ type: 'Button' })).filter(button => button.key?.startsWith('take:docs/tasks/')).length
      expect(await tasks(), surface).toBe(8)
      expect(await ui.find({ type: 'Text', text: 'показано 8 з 12' }), surface).toBeDefined()
      expect(await ui.find({ type: 'Button', key: 'more:tasks' }), surface).toBeDefined()
      expect((await ui.find({ key: 'more:tasks' }))?.text, surface).toBe('Усі')
      await ui.press({ key: 'more:tasks' })
      expect(await tasks(), surface).toBe(12)
      expect((await ui.find({ key: 'more:tasks' }))?.text, surface).toBe('Менше')
      expect(await ui.find({ type: 'Text', text: 'показано 8 з 12' }), surface).toBeUndefined()
      await ui.press({ key: 'more:tasks' })
      expect(await tasks(), surface).toBe(8)
      await ui.unmount()
    }
    // the toggling read nothing
    expect(scans(w)).toBe(1)
  })

  test('a section of eight rows or fewer has no toggle', async ($, on) => {
    const files: Record<string, Entry> = {}
    for (let i = 0; i < 8; i++) files[`docs/tasks/t${i}/README.md`] = `---\nstatus: wip\nupdated: 2026-10-${10 + i}\n---\n`
    const w = world(on, { files, dirs: [] })
    await open($, w)
    const ui = await mount($, 'desktop')
    expect(await ui.find({ type: 'Text', text: 'Задачі в роботі (8)' })).toBeDefined()
    expect(await ui.find({ key: 'more:tasks' })).toBeUndefined()
    await ui.unmount()
  })

  test('a reload with the pane still open reads once, and a second reload draws the kept rows', async ($, on) => {
    const w = world(on)
    w.panes.set(PANE, 'Що відкрито')
    await start($)
    await w.clock.advance(1)
    expect(scans(w)).toBe(1)
    await start($)
    await w.clock.advance(1)
    expect(scans(w)).toBe(1)
    const ui = await mount($, 'desktop')
    expect(await ui.find({ type: 'Text', text: 'Задачі в роботі (12)' })).toBeDefined()
    await ui.unmount()
  })

  test('a session that starts with the pane closed reads nothing until the pane opens', async ($, on) => {
    const w = world(on)
    await start($)
    await w.clock.advance(60 * SECOND)
    expect(w.traffic.lists).toEqual([])
    expect(w.traffic.reads).toEqual([])
    // control: the same world reads as soon as the pane opens
    await backlog($)
    await w.clock.advance(1)
    expect(scans(w)).toBe(1)
    expect(w.traffic.reads.length).toBeGreaterThan(0)
  })
})
