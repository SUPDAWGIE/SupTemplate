// The mod through the engine: the question, /sup-handoff-now, the marker wait, /clear, the resume line,
// failure reports, conversation switches and a restart. The test's hooks stand for the engine: an
// in-memory session, store, file system and command runner. Expected texts are written out here, not
// computed by the functions under test.
//
// The world starts with the handoff target set to `clear`, so every test above the "handoff target"
// sections describes the clear flow; the session target, the default, has its own sections at the end, which remove that file or set `session`.
import { describe, expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import type { Engine, MockClock } from 'claude-code/testing'
import { markerPathFor, skillRequestText } from '../hooks/flow'
import type { SessionMark } from '../hooks/flow'

const ROOT = 'D:/repo'
const NOW = 1_000_000
const MINUTE = 60_000
const DOC = 'docs/tasks/demo/handoff-2026-10-20.md'
const OLD = 'old-1'
const NEW = 'new-2'
const MARKER = markerPathFor(OLD)
const TARGET = 'production/session-state/handoff/target.json'
const QUESTION_41 = 'Контекст 41%. Передати роботу в чистий контекст?'
const QUESTION_45 = 'Контекст 45%. Передати роботу в чистий контекст?'
const READ_DOC = `Read ${DOC} and continue the work.`

type File = { text: string; mtimeMs: number }

const fileKey = (path: string): string => path.replace(/\\/g, '/').replace(/\/+/g, '/').toLowerCase()

type World = ReturnType<typeof makeWorld>

function makeWorld($: Engine, on: On) {
  const clock: MockClock = mock.clock(on, { now: NOW })
  const w = {
    clock,
    sessionId: OLD,
    newIdOnClear: NEW,
    // the ids later clears move to, after newIdOnClear
    laterClearIds: ['new-3', 'new-4'] as string[],
    // owner commands typed during the handoff turn: the engine runs them before a later queued command
    ownerQueue: [] as { command: string; args: string }[],
    ownerResults: [] as string[],
    ended: [] as string[],
    failStoreWrite: (_key: string, _value: unknown): boolean => false,
    surfaces: ['desktop'] as string[],
    commandList: ['sup-handoff', 'clear'] as string[],
    files: new Map<string, File>(),
    store: {} as Record<string, unknown>,
    asks: [] as string[],
    answers: [] as (string | null)[],
    holdAnswerMs: 0,
    toasts: [] as string[],
    toastTimeouts: [] as (number | undefined)[],
    logs: [] as string[],
    debugLogs: [] as string[],
    /** The slash commands the mod registered. */
    registered: [] as { name: string; argumentHint: string | undefined }[],
    commands: [] as string[],
    submits: [] as { text: string; asUser: boolean }[],
    dropSubmit: (_text: string): string | undefined => undefined,
    processes: [] as { argv: string[]; cwd?: string }[],
    onRemove: async (): Promise<void> => undefined,
    // which session the engine's /clear ends; unset, the open one
    clearEnds: undefined as string | undefined,
    events: [] as string[],
    writeFile(rel: string, text: string, mtimeMs: number): void {
      w.files.set(fileKey(`${ROOT}/${rel}`), { text, mtimeMs })
    },
    hasFile(rel: string): boolean {
      return w.files.has(fileKey(`${ROOT}/${rel}`))
    },
    mark(id: string): SessionMark | undefined {
      return w.store[`s:${id}`] as SessionMark | undefined
    },
  }

  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  on('session.end', (_$, e) => ({ sessionId: e.sessionId }))
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_$, e) => ({ text: e.answer }))
  on('session.id', () => ({ value: w.sessionId }))
  on('session.surfaces', () => ({ value: w.surfaces as any }))
  on('session.root', () => ({ value: ROOT }))
  on('session.cwd', () => ({ value: ROOT }))
  on('store.get', (_$, e) => ({ value: w.store[e.key] }))
  on('store.set', (_$, e) => {
    if (w.failStoreWrite(e.key, e.value)) return { deny: 'store write failed (test)' }
    w.store[e.key] = JSON.parse(JSON.stringify(e.value))
    return { value: undefined }
  })
  on('store.delete', (_$, e) => {
    delete w.store[e.key]
    return { value: undefined }
  })
  on('store.keys', () => ({ value: Object.keys(w.store) }))
  on('ui.toast', (_$, e) => {
    w.toasts.push(e.text)
    w.toastTimeouts.push(e.timeoutMs)
    return { value: undefined }
  })
  on('ui.log', (_$, e) => {
    if (e.to === 'transcript') w.logs.push(e.text)
    else w.debugLogs.push(e.text)
    return { value: undefined }
  })
  on('tool.call', { tool: 'AskUserQuestion' }, async (_$, e) => {
    const questions = (e as any).questions as { question: string }[]
    const question = questions[0]?.question ?? ''
    w.asks.push(question)
    if (w.holdAnswerMs > 0) await clock.sleep(w.holdAnswerMs)
    const answer = w.answers.shift()
    if (answer === undefined || answer === null) return { deny: 'dismissed' } as any
    return { result: { questions, answers: { [question]: answer } } } as any
  })
  on('command.register', (_$, e) => {
    w.registered.push({ name: e.name, argumentHint: e.argumentHint })
    return { value: { command: e.name } }
  })
  on('command.list', () => ({ value: w.commandList.map(name => ({ name, description: '', source: 'user' as const })) }))
  on('command.run', async (_$, e) => {
    if (e.origin.kind === 'plugin' && w.ownerQueue.length > 0) {
      // the engine's queue is first in, first out: what the owner queued earlier runs first
      for (const item of w.ownerQueue.splice(0)) w.ownerResults.push(await owner($, w, item.command, item.args))
    }
    const who = e.origin.kind === 'composer' ? 'owner:' : ''
    w.commands.push(`${who}${e.command}${e.args ? ` ${e.args}` : ''}`)
    w.events.push(`command:${e.command}`)
    if (e.command === 'clear') {
      const ended = w.clearEnds ?? w.sessionId
      w.ended.push(`clear:${ended}`)
      await $.session.end({ reason: 'clear', sessionId: ended, resume: { id: ended } })
      w.sessionId = w.newIdOnClear
      w.newIdOnClear = w.laterClearIds.shift() ?? `${w.newIdOnClear}-next`
    }
    if (e.command === 'resume' || e.command === 'branch' || e.command === 'teleport') {
      const old = w.sessionId
      w.ended.push(`${e.command}:${old}`)
      await $.session.end({ reason: 'resume', sessionId: old, resume: { id: old } })
      w.sessionId = e.args || 'conv-b'
    }
    return { text: '' }
  })
  on('classic.Stop', () => ({}))
  on('prompt.submit', (_$, e) => {
    w.events.push('submit')
    const drop = w.dropSubmit(e.text)
    if (drop !== undefined) return { drop }
    w.submits.push({ text: e.text, asUser: (e.origin as any)?.asUser === true })
    return { text: e.text }
  })
  on('fs.stat', (_$, e) => {
    const file = w.files.get(fileKey(e.path))
    if (!file) return { deny: `ENOENT: ${e.path}` }
    return { value: { kind: 'file' as const, size: file.text.length, mtimeMs: file.mtimeMs, isLink: false } }
  })
  on('fs.read', (_$, e) => {
    const file = w.files.get(fileKey(e.path))
    return file ? { value: file.text } : { deny: `ENOENT: ${e.path}` }
  })
  on('fs.write', (_$, e) => {
    w.files.set(fileKey(e.path), { text: e.text, mtimeMs: clock.now() })
    w.events.push('write')
    return { value: undefined }
  })
  on('process.run', async (_$, e) => {
    const argv = [...e.argv]
    w.processes.push({ argv, cwd: e.init?.cwd })
    const done = (exitCode: number, stdout: string) => ({
      value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
    })
    w.events.push('process:remove')
    const target = argv.at(-1)
    if (argv[0] === 'python' && argv.join(' ').includes('os.remove') && target) w.files.delete(fileKey(target))
    await w.onRemove()
    return done(0, '')
  })
  // the clear target, as /sup-handoff-target clear writes it (see the header)
  w.writeFile(TARGET, '{"target":"clear","at":0}\n', 0)
  return w
}

async function flush(w: World): Promise<void> {
  for (let i = 0; i < 10; i++) await w.clock.settle()
}

async function start($: Engine, w: World): Promise<void> {
  await $.session.start({ cwd: ROOT, surface: null, isInteractive: false })
  await flush(w)
}

async function measure($: Engine, w: World, percent: number | undefined): Promise<void> {
  const context = percent === undefined ? { window: 1_000_000 } : { tokens: percent * 10_000, window: 1_000_000, percent }
  await $.session.measure({ context, rateLimits: [], changed: ['context'] })
  await flush(w)
}

async function turnStart($: Engine, w: World, turnId: string, text: string, agentId?: string): Promise<void> {
  await $.turn.start(agentId === undefined ? { text, turnId } : { text, turnId, agentId })
  await flush(w)
}

async function turnEnd($: Engine, w: World, turnId: string, agentId?: string): Promise<void> {
  const base = { answer: 'done', durationMs: 1_000, isAborted: false, turnId, reason: 'answer' as const }
  await $.turn.complete(agentId === undefined ? base : { ...base, agentId })
  await flush(w)
}

async function handoffNow($: Engine, w: World, args = ''): Promise<string | undefined> {
  const result = await $.command.run({
    command: 'sup-handoff-now',
    args,
    origin: { kind: 'composer' },
    presentation: { isFullscreen: false, columns: 120 },
  })
  await flush(w)
  return result.text
}

// A slash command the owner runs, as the engine raises it; its output text.
async function owner($: Engine, _w: World, command: string, args: string): Promise<string> {
  const result = await $.command.run({
    command,
    args,
    origin: { kind: 'composer' },
    presentation: { isFullscreen: false, columns: 120 },
  })
  return result.text ?? ''
}

async function turnEndNoFlush($: Engine, turnId: string): Promise<void> {
  await $.turn.complete({ answer: 'done', durationMs: 1_000, isAborted: false, turnId, reason: 'answer' })
}

// /resume or /branch: the process goes on under another session id.
async function switchTo($: Engine, w: World, id: string): Promise<void> {
  const old = w.sessionId
  w.sessionId = id
  await $.session.end({ reason: 'resume', sessionId: old, resume: { id: old } })
  await flush(w)
}

// The handoff turn as /sup-handoff runs it: the doc first, then the marker naming it.
async function writeHandoff($: Engine, w: World, markerText = `${DOC}\n`, docMtime?: number): Promise<void> {
  await turnStart($, w, 't1', `<command-name>/sup-handoff</command-name>\n<command-args>${MARKER}</command-args>`)
  await w.clock.advance(5_000)
  await flush(w)
  w.writeFile(DOC, '# handoff\n', docMtime ?? w.clock.now())
  w.writeFile(MARKER, markerText, w.clock.now())
}

describe('the question', () => {
  test('asks at the threshold, then 10 points above the answered percent after Не зараз', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Не зараз', 'Не зараз']
    await start($, w)
    await measure($, w, 39)
    expect(w.asks).toEqual([])
    await measure($, w, 41)
    expect(w.asks).toEqual([QUESTION_41])
    await measure($, w, 45)
    await measure($, w, 50)
    expect(w.asks.length).toBe(1)
    await measure($, w, 51)
    expect(w.asks).toEqual([QUESTION_41, 'Контекст 51%. Передати роботу в чистий контекст?'])
  })

  test('a dismissed question counts as Не зараз', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = [null]
    await start($, w)
    await measure($, w, 42)
    await measure($, w, 50)
    expect(w.asks.length).toBe(1)
    await measure($, w, 52)
    expect(w.asks.length).toBe(2)
  })

  test('the askAtPercent option moves the threshold', { options: { askAtPercent: 60 } }, async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Не зараз']
    await start($, w)
    await measure($, w, 59)
    expect(w.asks).toEqual([])
    await measure($, w, 60)
    expect(w.asks).toEqual(['Контекст 60%. Передати роботу в чистий контекст?'])
  })

  test('askAtPercent 0 turns the question off; /sup-handoff-now still works', { options: { askAtPercent: 0 } }, async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await measure($, w, 99)
    expect(w.asks).toEqual([])
    await handoffNow($, w)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('never twice at once', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Не зараз']
    w.holdAnswerMs = 60_000
    await start($, w)
    await measure($, w, 50)
    await measure($, w, 55)
    expect(w.asks.length).toBe(1)
    await w.clock.advance(60_000)
    await flush(w)
    await measure($, w, 59)
    expect(w.asks.length).toBe(1)
    await measure($, w, 60)
    expect(w.asks.length).toBe(2)
  })

  test('no question without a surface someone sees (a headless or background session)', async ($, on) => {
    const w = makeWorld($, on)
    w.surfaces = []
    await start($, w)
    await measure($, w, 80)
    expect(w.asks).toEqual([])
  })

  test('no question while a handoff is pending', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await measure($, w, 90)
    expect(w.asks).toEqual([])
    const again = await handoffNow($, w)
    expect(again).toContain('вже триває')
    expect(again).toContain('/sup-handoff-now cancel')
    expect(w.commands.length).toBe(1)
  })

  test('a measure with no context figure neither asks nor re-arms', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Передати']
    await start($, w)
    await measure($, w, 45)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits.length).toBe(1)
    await measure($, w, undefined)
    await measure($, w, 45)
    expect(w.asks.length).toBe(1)
  })

  test('C6: a measure during a running turn waits for the end of the turn', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Не зараз']
    await start($, w)
    await turnStart($, w, 't5', 'an owner prompt')
    await measure($, w, 45)
    expect(w.asks).toEqual([])
    await turnEnd($, w, 't5')
    expect(w.asks).toEqual([QUESTION_45])
  })
})

// The classic Stop hook as the engine raises it at a main turn's end, with the background work in flight.
async function stopWith($: Engine, w: World, tasks: number): Promise<void> {
  const background_tasks = Array.from({ length: tasks }, (_, i) => ({
    id: `bg${i}`,
    type: i % 2 === 0 ? 'subagent' : 'shell',
    status: 'running',
    description: `background job ${i}`,
  }))
  await $.classic.Stop({ stop_hook_active: false, background_tasks })
  await flush(w)
}

describe('background work', () => {
  test('the question waits while a background job runs and comes once none is left', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await turnStart($, w, 't1', 'work')
    await turnEnd($, w, 't1')
    await stopWith($, w, 2)
    await measure($, w, 45)
    expect(w.asks).toEqual([])
    // a background job ended: its notification runs a turn, and that turn's Stop still lists one
    await turnStart($, w, 't2', 'notification')
    await turnEnd($, w, 't2')
    await stopWith($, w, 1)
    expect(w.asks).toEqual([])
    await turnStart($, w, 't3', 'notification')
    await turnEnd($, w, 't3')
    await stopWith($, w, 0)
    expect(w.asks).toEqual([QUESTION_45])
  })

  test('with no background work the question comes at the threshold as before', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await turnStart($, w, 't1', 'work')
    await turnEnd($, w, 't1')
    await stopWith($, w, 0)
    await measure($, w, 45)
    expect(w.asks).toEqual([QUESTION_45])
  })

  test('/sup-handoff-now is not held back by background work: the owner chose the moment', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await stopWith($, w, 1)
    expect(await handoffNow($, w)).toContain('/sup-handoff')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })
})

describe('the handoff', () => {
  test('Передати runs /sup-handoff with the marker path, clears after the handoff turn and resumes', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Передати']
    await start($, w)
    await measure($, w, 45)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
    expect(w.hasFile(MARKER)).toBe(false)
    expect(w.hasFile(DOC)).toBe(true)
    // the marker goes while the handed-off session is still open, and removing it is the only process
    expect(w.events.filter(name => name !== 'command:sup-handoff')).toEqual([
      'process:remove',
      'command:clear',
      'submit',
    ])
    expect(w.toasts).toEqual([])
    expect(w.logs).toEqual([])
  })

  test('the resume line goes out when /clear keeps the session id too', async ($, on) => {
    const w = makeWorld($, on)
    w.newIdOnClear = OLD
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
  })

  test('stale measures after /clear do not ask; a measure below the threshold re-arms', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Передати', 'Не зараз']
    await start($, w)
    await measure($, w, 45)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.sessionId).toBe(NEW)
    await measure($, w, 46)
    await measure($, w, 47)
    expect(w.asks.length).toBe(1)
    await measure($, w, 8)
    await measure($, w, 41)
    expect(w.asks).toEqual([QUESTION_45, QUESTION_41])
  })

  test('/sup-handoff-now runs the same flow without the question', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    expect(await handoffNow($, w)).toContain('/sup-handoff')
    expect(w.asks).toEqual([])
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('/sup-handoff-now, /sup-handoff-auto and /sup-handoff-target are registered at the start, under no other name', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    expect(w.registered).toEqual([
      { name: 'sup-handoff-now', argumentHint: '[cancel | нотатка]' },
      { name: 'sup-handoff-auto', argumentHint: '[off | autopilot | always]' },
      { name: 'sup-handoff-target', argumentHint: '[session | clear]' },
    ])
  })

  test("/sup-handoff-now with text carries it into the fresh context's first message, after the read step", async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    const note = '/sup-code-review src/search.ts мої коменти по зробленій роботі'
    expect(await handoffNow($, w, `  ${note}  `)).toContain('нотатк')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([{ text: `${READ_DOC}\nThe owner's note, sent with /sup-handoff-now: ${note}`, asUser: true }])
  })

  test('a note sent while a handoff waits for its marker joins that handoff', async ($, on) => {
    const w = makeWorld($, on)
    w.answers = ['Передати']
    await start($, w)
    await measure($, w, 45)
    expect(await handoffNow($, w, 'ще коментар')).toContain('нотатк')
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits).toEqual([{ text: `${READ_DOC}\nThe owner's note, sent with /sup-handoff-now: ще коментар`, asUser: true }])
  })

  test('/sup-handoff-now cancel still cancels and is never taken as a note', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    expect(await handoffNow($, w, 'cancel')).toContain('скасовано')
    expect(w.submits).toEqual([])
  })

  test('asks Claude to run the skill when it is not a listed slash command', async ($, on) => {
    const w = makeWorld($, on)
    w.commandList = ['clear']
    await start($, w)
    await handoffNow($, w)
    expect(w.commands).toEqual([])
    expect(w.toasts).toEqual([])
    expect(w.submits).toEqual([{ text: skillRequestText(MARKER), asUser: true }])
    expect(w.submits[0]?.text.startsWith('/')).toBe(false)
    expect(w.submits[0]?.text).toContain(MARKER)
    // that prompt's turn is the handoff turn: it carries the marker path
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual(['clear'])
    expect(w.submits.length).toBe(2)
  })

  test('nothing happens on a subagent turn: only the main handoff turn ends the wait', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 'sub-1', `/sup-handoff ${MARKER}`, 'agent-a')
    await writeHandoff($, w)
    await turnEnd($, w, 'sub-1', 'agent-a')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.asks).toEqual([])
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits.length).toBe(1)
  })

})

describe('the marker, through the hooks', () => {
  test('missing when the handoff turn ends: cancelled, no /clear, the report kept in the transcript', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `/sup-handoff ${MARKER}`)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('без маркера')
    expect(w.logs[0]).toContain(MARKER)
    expect(w.logs[0]).toContain('Контекст не очищено')
    expect(w.toasts).toEqual(w.logs)
    expect(w.toastTimeouts).toEqual([30_000])
    expect(await handoffNow($, w)).toContain('/sup-handoff')
  })

  test('older than the start of the handoff: not taken, and the handoff turn end cancels', async ($, on) => {
    const w = makeWorld($, on)
    w.writeFile(DOC, '# old handoff\n', NOW - 120_000)
    w.writeFile(MARKER, DOC, NOW - 120_000)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `/sup-handoff ${MARKER}`)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('старіший')
  })

  test('fresh: taken as soon as the handoff turn ends', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    expect(w.submits).toEqual([])
    await turnEnd($, w, 't1')
    expect(w.submits.length).toBe(1)
  })

  test('a turn that began before the handoff ends without a marker and does not cancel it', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await turnStart($, w, 't0', 'an earlier prompt')
    await handoffNow($, w)
    await turnEnd($, w, 't0')
    expect(w.toasts).toEqual([])
    expect(w.logs).toEqual([])
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits.length).toBe(1)
  })

  test('C2: a marker naming a missing doc gives no /clear and shows the failure with that path', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w, 'docs/tasks/demo/missing.md\n')
    w.files.delete(fileKey(`${ROOT}/${DOC}`))
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('файл, якого немає')
    expect(w.logs[0]).toContain('Документ: docs/tasks/demo/missing.md')
    expect(w.logs[0]).toContain('Контекст не очищено')
    expect(w.toastTimeouts).toEqual([30_000])
  })

  test('C2: a marker naming a doc older than the start gives no /clear and shows the failure', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w, `${DOC}\n`, NOW - 60_000)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('не оновлено під час передачі')
    expect(w.logs[0]).toContain(`Документ: ${DOC}`)
  })

  test('C2: a marker naming a path outside the repository gives no /clear and shows the failure', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w, '../outside/handoff.md\n')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('не містить шляху всередині репозиторію')
    expect(w.logs[0]).toContain('../outside/handoff.md')
  })
})

describe('the wait window', () => {
  test('C6: the 15 minutes count from the start of the handoff turn, not from the start of the handoff', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    // the handoff queues behind a long owner turn
    await w.clock.advance(20 * MINUTE)
    await flush(w)
    expect(w.toasts).toEqual([])
    expect(w.logs).toEqual([])
    await turnStart($, w, 't1', `/sup-handoff ${MARKER}`)
    await w.clock.advance(14 * MINUTE)
    await flush(w)
    expect(w.logs).toEqual([])
    await w.clock.advance(2 * MINUTE)
    await flush(w)
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('15 хвилин від початку ходу')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('C6: a handoff whose turn never starts is cancelled after an hour', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await w.clock.advance(59 * MINUTE)
    await flush(w)
    expect(w.logs).toEqual([])
    await w.clock.advance(2 * MINUTE + 2_000)
    await flush(w)
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('не почався за 60 хвилин')
    expect(await handoffNow($, w)).toContain('/sup-handoff')
  })
})

describe('failures', () => {
  test('C3: a dropped resume line after /clear is reported with the whole line to send', async ($, on) => {
    const w = makeWorld($, on)
    w.dropSubmit = text => (text.includes('continue the work') ? 'refused by a test hook' : undefined)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('контекст уже очищено')
    expect(w.logs[0]).toContain('refused by a test hook')
    expect(w.logs[0]).toContain(READ_DOC)
    expect(w.toasts).toEqual(w.logs)
    expect(w.toastTimeouts).toEqual([30_000])
    expect(w.mark(NEW)?.pending).toBeNull()
  })

  test('C3: a dropped skill request is reported and the handoff cancelled', async ($, on) => {
    const w = makeWorld($, on)
    w.commandList = ['clear']
    w.dropSubmit = text => (text.startsWith('Use the sup-handoff skill') ? 'refused by a test hook' : undefined)
    await start($, w)
    await handoffNow($, w)
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('відхилено')
    expect(w.logs[0]).toContain('refused by a test hook')
    expect(w.logs[0]).toContain('Документ передачі ще не записано')
    expect(w.logs[0]).toContain(MARKER)
    expect(w.mark(OLD)?.pending).toBeNull()
    w.dropSubmit = () => undefined
    expect(await handoffNow($, w)).toContain('/sup-handoff')
  })
})

describe('another conversation', () => {
  test('C5: a stale handoff of the conversation switched to is expired, so the question and /sup-handoff-now work', async ($, on) => {
    const w = makeWorld($, on)
    const stale: SessionMark = {
      askAt: 40,
      base: 40,
      isArmed: false,
      pending: {
        oldSessionId: 'conv-b',
        markerPath: markerPathFor('conv-b'),
        startedAt: NOW - 2 * 60 * MINUTE,
        writeTurnId: null,
        phase: 'writing',
      },
      at: NOW - 2 * 60 * MINUTE,
    }
    w.store['s:conv-b'] = stale
    w.answers = ['Не зараз']
    await start($, w)
    await switchTo($, w, 'conv-b')
    await measure($, w, 45)
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('вікно очікування минуло')
    expect(w.logs[0]).toContain(markerPathFor('conv-b'))
    expect(w.asks).toEqual([QUESTION_45])
    expect(await handoffNow($, w)).toContain('/sup-handoff')
    expect(w.commands).toEqual([`sup-handoff ${markerPathFor('conv-b')}`])
  })

  test('C5: a switch before the handoff turn ends runs no /clear; the handoff stays with its conversation', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await switchTo($, w, 'conv-b')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.hasFile(MARKER)).toBe(true)
    expect(w.mark(OLD)?.pending?.phase).toBe('writing')
  })

  test('C5: a session switch outside the guarded commands, after the marker is taken: no /clear, and the report names both sessions', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    w.onRemove = async () => {
      w.sessionId = 'conv-b'
    }
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('перед /clear відкрита інша сесія (conv-b), а не передана (old-1)')
    expect(w.logs[0]).toContain(`Документ: ${DOC}`)
    expect(w.mark(OLD)?.pending).toBeNull()
  })

  test('C5: a /clear that ended another session is reported with the way back to that session, and no resume line goes there', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    // only a switch outside the guarded commands could do this; the engine stands in for one
    w.clearEnds = 'conv-b'
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('/resume conv-b')
    expect(w.logs[0]).toContain(`Документ: ${DOC}`)
  })
})

describe('the owner\'s commands during a handoff', () => {
  test('C5: a /resume queued before the mod\'s /clear is refused, so that /clear ends the handed-off session', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    // typed during the handoff turn: the engine runs it before the /clear the mod queues later
    w.ownerQueue.push({ command: 'resume', args: 'conv-b' })
    await turnEnd($, w, 't1')
    expect(w.ownerResults.length).toBe(1)
    expect(w.ownerResults[0]).toContain('/sup-handoff-now cancel')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.ended).toEqual(['clear:old-1'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
    expect(w.logs).toEqual([])
  })

  test('C5: a /resume run between the handoff turn and the taking of the marker is refused too', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await turnEndNoFlush($, 't1')
    expect(await owner($, w, 'resume', 'conv-b')).toContain('/sup-handoff-now cancel')
    await flush(w)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.ended).toEqual(['clear:old-1'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
  })

  test('C5: /branch and /teleport are refused while a handoff is pending; /sup-handoff-now cancel lets them through', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    expect(await owner($, w, 'branch', '')).toContain('/sup-handoff-now cancel')
    expect(await owner($, w, 'teleport', '')).toContain('/sup-handoff-now cancel')
    expect(w.ended).toEqual([])
    await handoffNow($, w, 'cancel')
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('/sup-handoff-now cancel')
    expect(w.mark(OLD)?.pending).toBeNull()
    await owner($, w, 'resume', 'conv-b')
    await flush(w)
    expect(w.ended).toEqual(['resume:old-1'])
  })

  test('C5: the owner\'s /clear during the handoff turn, after the handoff was written, still sends the resume line', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await turnEndNoFlush($, 't1')
    await owner($, w, 'clear', '')
    await flush(w)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'owner:clear'])
    expect(w.ended).toEqual(['clear:old-1'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
    expect(w.logs).toEqual([])
    expect(w.mark(OLD)).toBeUndefined()
    expect(w.hasFile(MARKER)).toBe(false)
  })

  test('C5: the owner\'s /clear before the handoff was written is reported plainly, with the way back', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `/sup-handoff ${MARKER}`)
    await turnEndNoFlush($, 't1')
    await owner($, w, 'clear', '')
    await flush(w)
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('ваш власний /clear')
    expect(w.logs[0]).toContain('/resume old-1')
    expect(w.logs[0]).not.toContain('/resume або /branch')
    expect(w.mark(OLD)).toBeUndefined()
    expect(await handoffNow($, w)).toContain('/sup-handoff')
  })

  test('C5: the owner\'s /clear queued before the mod\'s own is answered by the mod, which clears the handed-off session', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    w.ownerQueue.push({ command: 'clear', args: '' })
    await turnEnd($, w, 't1')
    expect(w.ownerResults).toEqual([
      'sup-handoff: передача саме очищує контекст і надсилає продовження; окремий /clear не потрібен.',
    ])
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.ended).toEqual(['clear:old-1'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
  })
})

describe('reports come before the store write', () => {
  test('an expired handoff is reported even when the store write after it fails', async ($, on) => {
    const w = makeWorld($, on)
    const stale: SessionMark = {
      askAt: 40,
      base: 40,
      isArmed: false,
      pending: {
        oldSessionId: OLD,
        markerPath: MARKER,
        startedAt: NOW - 3 * 60 * MINUTE,
        writeTurnId: 't1',
        writeStartedAt: NOW - 3 * 60 * MINUTE,
        phase: 'writing',
      },
      at: NOW - 3 * 60 * MINUTE,
    }
    w.store[`s:${OLD}`] = stale
    w.failStoreWrite = () => true
    await start($, w)
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('вікно очікування минуло')
  })

  test('a dropped resume line is reported even when the store write after it fails', async ($, on) => {
    const w = makeWorld($, on)
    w.dropSubmit = text => (text.includes('continue the work') ? 'refused by a test hook' : undefined)
    w.failStoreWrite = (key, value) => key === `s:${NEW}` && (value as SessionMark).pending === null
    await start($, w)
    await handoffNow($, w)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('контекст уже очищено')
    expect(w.logs[0]).toContain(READ_DOC)
  })
})

// C8: the restart test seeds the record a first run stored, typed as the mod's store record, so a
// drift between what save() writes and what the loader accepts turns these red.
let captured: SessionMark | undefined

describe('a restart', () => {
  test('C8: first run: the record a handoff stores once its turn has started', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `/sup-handoff ${MARKER}`)
    const record = w.mark(OLD)
    expect(record?.pending?.phase).toBe('writing')
    expect(record?.pending?.markerPath).toBe(MARKER)
    expect(record?.pending?.writeTurnId).toBe('t1')
    expect(record?.pending?.writeStartedAt).toBe(NOW)
    captured = record
  })

  test('C8: a restarted process resumes the handoff from the captured record', async ($, on) => {
    if (captured === undefined) throw new Error('the first-run test stored no record to restart from')
    const seed: SessionMark = JSON.parse(JSON.stringify(captured))
    const w = makeWorld($, on)
    w.store[`s:${OLD}`] = seed
    w.writeFile(DOC, '# handoff\n', NOW + 1_000)
    w.writeFile(MARKER, `${DOC}\n`, NOW + 1_000)
    await start($, w)
    await w.clock.advance(3_000)
    await flush(w)
    expect(w.commands).toEqual(['clear'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
  })
})

const AUTO = 'production/session-state/handoff/auto-mode.json'
const REGISTRY = 'production/run-dashboard/registry.js'
const COUNTDOWN_MS = 30_000
const USAGE = 'Використання: /sup-handoff-auto [off | autopilot | always]'
const NOTE_45 = `${READ_DOC}\nThe owner's note, sent with /sup-handoff-now: ще коментар`
const countdown = (percent: number): string =>
  `sup-handoff: контекст ${percent}%. Передаю роботу в чистий контекст за 30 с. Скасувати: /sup-handoff-now cancel`

const fileText = (w: World, rel: string): string | undefined => w.files.get(fileKey(`${ROOT}/${rel}`))?.text

// The mode file as /sup-handoff-auto writes it.
function setMode(w: World, mode: string): void {
  w.writeFile(AUTO, JSON.stringify({ mode, at: NOW - MINUTE }), NOW - MINUTE)
}

// A run-dashboard registry entry as tools/run_dashboard/run_state.py writes it at init.
const runEntry = (over: Record<string, unknown> = {}) => ({
  runId: 'demo--20261022T100000--ab12',
  slug: 'demo',
  title: 'Demo',
  status: 'active',
  startedAt: '2026-10-22T13:00:00+03:00',
  updatedAt: '2026-10-22T13:05:00+03:00',
  finishedAt: null,
  sessionId: OLD,
  state: 'runs/demo--20261022T100000--ab12/state.js',
  ...over,
})
const registryText = (...runs: unknown[]): string => `window.REGISTRY =\n${JSON.stringify({ runs }, null, 2)}\n`

async function autoCommand($: Engine, w: World, args: string): Promise<string> {
  const text = await owner($, w, 'sup-handoff-auto', args)
  await flush(w)
  return text
}

async function wait(w: World, ms: number): Promise<void> {
  await w.clock.advance(ms)
  await flush(w)
}

describe('/sup-handoff-auto', () => {
  test('each mode is written to the mode file and answered in plain words', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    const said: Record<string, string> = {}
    for (const mode of ['always', 'autopilot', 'off']) {
      said[mode] = await autoCommand($, w, mode)
      expect(JSON.parse(fileText(w, AUTO) ?? 'null'), mode).toEqual({ mode, at: NOW })
    }
    expect(said.always).toContain('завжди')
    expect(said.always).toContain('30 с')
    expect(said.autopilot).toContain('під час автопілота')
    expect(said.autopilot).toContain('AutoPilot')
    expect(said.off).toContain('вимкнено')
    expect(said.off).toContain('питає')
    expect(w.commands).toEqual([])
  })

  test('with no argument it shows the current mode and what it means; no file is off', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    const none = await autoCommand($, w, '')
    expect(none).toContain('вимкнено')
    expect(none).toContain('/sup-handoff-auto')
    expect(w.hasFile(AUTO)).toBe(false)
    setMode(w, 'autopilot')
    const autopilot = await autoCommand($, w, '  ')
    expect(autopilot).toContain('під час автопілота')
    expect(autopilot).toContain('AutoPilot')
    w.writeFile(AUTO, '{"mode": "sometimes"}', NOW)
    expect(await autoCommand($, w, '')).toContain('вимкнено')
  })

  test('anything else gets a short usage line and writes nothing', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    expect(await autoCommand($, w, 'sometimes')).toBe(USAGE)
    expect(await autoCommand($, w, 'always now')).toBe(USAGE)
    expect(w.hasFile(AUTO)).toBe(false)
  })
})

describe('automatic handoff', () => {
  test('off still asks, as before', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'off')
    w.answers = ['Не зараз']
    await start($, w)
    await measure($, w, 45)
    expect(w.asks).toEqual([QUESTION_45])
    expect(w.toasts).toEqual([])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([])
  })

  test('always counts down 30 s, then runs the same /sup-handoff as Передати, with no question', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await autoCommand($, w, 'always')
    await measure($, w, 45)
    expect(w.asks).toEqual([])
    expect(w.toasts).toEqual([countdown(45)])
    expect(w.logs).toEqual([countdown(45)])
    expect(w.commands).toEqual([])
    // a measure during the countdown starts no second one
    await measure($, w, 47)
    await wait(w, COUNTDOWN_MS - 1)
    expect(w.commands).toEqual([])
    await wait(w, 1)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`, 'clear'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
    expect(w.asks).toEqual([])
    expect(w.toasts).toEqual([countdown(45)])
  })

  test('autopilot with a live run of this session counts down and hands off', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'autopilot')
    w.writeFile(REGISTRY, registryText(runEntry({ sessionId: 'other-9' }), runEntry({ runId: 'mine--20261022T110000--cd34' })), NOW)
    await start($, w)
    await measure($, w, 45)
    expect(w.asks).toEqual([])
    expect(w.toasts).toEqual([countdown(45)])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('autopilot still counts down after a handoff gave the session a new id: the run it started stays its own', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'autopilot')
    w.writeFile(REGISTRY, registryText(runEntry()), NOW)
    await start($, w)
    await measure($, w, 45)
    await wait(w, COUNTDOWN_MS)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.sessionId).toBe(NEW)
    await measure($, w, 8)
    await measure($, w, 45)
    expect(w.asks).toEqual([])
    expect(w.toasts).toEqual([countdown(45), countdown(45)])
  })

  const notMine: [string, (w: World) => void][] = [
    [
      'a finished run of this session',
      w =>
        w.writeFile(REGISTRY, registryText(runEntry({ status: 'finished', finishedAt: '2026-10-22T14:00:00+03:00' })), NOW),
    ],
    ["another session's live run", w => w.writeFile(REGISTRY, registryText(runEntry({ sessionId: 'other-9' })), NOW)],
    ['no registry', () => undefined],
    ['a registry that does not parse', w => w.writeFile(REGISTRY, 'window.REGISTRY = {"runs": [', NOW)],
  ]
  for (const [name, arrange] of notMine) {
    test(`autopilot asks as before with ${name}`, async ($, on) => {
      const w = makeWorld($, on)
      setMode(w, 'autopilot')
      arrange(w)
      w.answers = ['Не зараз']
      await start($, w)
      await measure($, w, 45)
      expect(w.asks).toEqual([QUESTION_45])
      expect(w.toasts).toEqual([])
      await wait(w, COUNTDOWN_MS)
      expect(w.commands).toEqual([])
    })
  }

  test('background work at the end of the countdown holds the handoff until a turn ends with none', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    expect(w.toasts).toEqual([countdown(45)])
    // a background job started meanwhile: the next turn's end lists it
    await turnStart($, w, 't2', 'more work')
    await turnEnd($, w, 't2')
    await stopWith($, w, 1)
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([])
    // the job's notification runs a turn whose end lists none: the countdown starts again
    await turnStart($, w, 't3', 'notification')
    await turnEnd($, w, 't3')
    await stopWith($, w, 0)
    expect(w.toasts).toEqual([countdown(45), countdown(45)])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    expect(w.asks).toEqual([])
  })

  test('a turn running at the end of the countdown holds the handoff until that turn ends', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    await turnStart($, w, 't5', 'an owner prompt')
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([])
    await turnEnd($, w, 't5')
    expect(w.toasts).toEqual([countdown(45), countdown(45)])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('/sup-handoff-now cancel during the countdown counts as Не зараз: nothing runs, the threshold rises 10 points', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    const said = await handoffNow($, w, 'cancel')
    expect(said).toContain('скасовано')
    expect(said).toContain('55%')
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([])
    expect(w.submits).toEqual([])
    expect(w.mark(OLD)?.askAt).toBe(55)
    await measure($, w, 54)
    expect(w.toasts).toEqual([countdown(45)])
    await measure($, w, 55)
    expect(w.toasts).toEqual([countdown(45), countdown(55)])
  })

  test('a cancel while the handoff is held also counts as Не зараз', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    await turnStart($, w, 't5', 'an owner prompt')
    await wait(w, COUNTDOWN_MS)
    expect(await handoffNow($, w, 'cancel')).toContain('скасовано')
    await turnEnd($, w, 't5')
    await wait(w, COUNTDOWN_MS)
    expect(w.toasts).toEqual([countdown(45)])
    expect(w.commands).toEqual([])
    expect(w.mark(OLD)?.askAt).toBe(55)
  })

  test('/sup-handoff-now with a note during the countdown starts the handoff at once, with that note', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    expect(await handoffNow($, w, 'ще коментар')).toContain('нотатк')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([{ text: NOTE_45, asUser: true }])
  })

  test('a plain /sup-handoff-now during the countdown starts the handoff at once', async ($, on) => {
    const w = makeWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    expect(await handoffNow($, w)).toContain('/sup-handoff')
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })
})

// ── the handoff target ──────────────────────────────────────────────────────────────────────────

const S_MARKER = 'production/session-state/handoff/old-1.session.path'
const S_NOTE = 'production/session-state/handoff/old-1.note.txt'
const S_CANCEL = 'production/session-state/handoff/old-1.cancel'
const TARGET_USAGE_TEXT = 'Використання: /sup-handoff-target [session | clear]'
const CONTINUED =
  `sup-handoff: роботу продовжено в новій сесії local_abc123. Документ передачі: ${DOC}. ` +
  'Ця сесія лишається як є, для читання; контекст не очищено.'

async function targetCommand($: Engine, w: World, args: string): Promise<string> {
  const text = await owner($, w, 'sup-handoff-target', args)
  await flush(w)
  return text
}

describe('command replies', () => {
  // The engine prints a plugin's command reply after the plugin's own name, so a reply that starts
  // with "sup-handoff:" would read "sup-handoff: sup-handoff: ..." in the app.
  test('no command reply repeats the plugin name the engine already prints', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    const replies = [
      await autoCommand($, w, ''),
      await autoCommand($, w, 'off'),
      await autoCommand($, w, 'bogus'),
      await targetCommand($, w, ''),
      await targetCommand($, w, 'session'),
      await targetCommand($, w, 'bogus'),
      (await handoffNow($, w, 'cancel')) ?? '',
    ]
    for (const reply of replies) expect(reply.startsWith('sup-handoff:')).toBe(false)
  })
})

// The handoff turn of a session-target handoff: the doc, then the marker with its new-session line.
async function writeSessionHandoff($: Engine, w: World, secondLine: string | null): Promise<void> {
  await turnStart($, w, 't1', `<command-name>/sup-handoff</command-name>\n<command-args>${S_MARKER}</command-args>`)
  await w.clock.advance(5_000)
  await flush(w)
  w.writeFile(DOC, '# handoff\n', w.clock.now())
  w.writeFile(S_MARKER, secondLine === null ? `${DOC}\n` : `${DOC}\n${secondLine}\n`, w.clock.now())
}

describe('/sup-handoff-target', () => {
  test('each target is written to its own file and answered in plain words; the auto mode file is left alone', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    setMode(w, 'always')
    const said: Record<string, string> = {}
    for (const target of ['clear', 'session']) {
      said[target] = await targetCommand($, w, `  ${target.toUpperCase()} `)
      expect(JSON.parse(fileText(w, TARGET) ?? 'null'), target).toEqual({ target, at: NOW })
    }
    expect(said.session).toContain('у нову сесію')
    expect(said.session).toContain('для читання')
    expect(said.clear).toContain('очищенням контексту')
    expect(JSON.parse(fileText(w, AUTO) ?? 'null')).toEqual({ mode: 'always', at: NOW - MINUTE })
    expect(w.commands).toEqual([])
  })

  test('with no argument it shows the target in force; a missing or unknown file is session', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    expect(await targetCommand($, w, '')).toContain('очищенням контексту')
    w.files.delete(fileKey(`${ROOT}/${TARGET}`))
    const none = await targetCommand($, w, '')
    expect(none).toContain('у нову сесію')
    expect(none).toContain('/sup-handoff-target')
    expect(w.hasFile(TARGET)).toBe(false)
    w.writeFile(TARGET, '{"target":"somewhere"}', NOW)
    expect(await targetCommand($, w, ' ')).toContain('у нову сесію')
  })

  test('anything else gets a short usage line and writes nothing', async ($, on) => {
    const w = makeWorld($, on)
    w.files.delete(fileKey(`${ROOT}/${TARGET}`))
    await start($, w)
    expect(await targetCommand($, w, 'elsewhere')).toBe(TARGET_USAGE_TEXT)
    expect(await targetCommand($, w, 'session now')).toBe(TARGET_USAGE_TEXT)
    expect(w.hasFile(TARGET)).toBe(false)
  })
})

describe('the session target', () => {
  // the default: no target file at all
  const sessionWorld = ($: Engine, on: On): World => {
    const w = makeWorld($, on)
    w.files.delete(fileKey(`${ROOT}/${TARGET}`))
    return w
  }

  test('the default target passes the .session.path marker, and the question names a new session', async ($, on) => {
    const w = sessionWorld($, on)
    w.answers = ['Передати']
    await start($, w)
    await measure($, w, 45)
    expect(w.asks).toEqual(['Контекст 45%. Передати роботу в нову сесію?'])
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
  })

  test('/sup-handoff-target clear passes the old .path marker again', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await targetCommand($, w, 'clear')
    await handoffNow($, w)
    expect(w.commands).toEqual([`sup-handoff ${MARKER}`])
  })

  test('a marker naming the new session: no /clear, no resume line, a report, and the handoff is over', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    expect(await handoffNow($, w)).toContain('нову сесію')
    await writeSessionHandoff($, w, 'new-session: local_abc123')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.ended).toEqual([])
    expect(w.submits).toEqual([])
    expect(w.sessionId).toBe(OLD)
    expect(w.logs).toEqual([CONTINUED])
    expect(w.toasts).toEqual([CONTINUED])
    expect(w.hasFile(S_MARKER)).toBe(false)
    expect(w.hasFile(DOC)).toBe(true)
    expect(w.mark(OLD)?.pending).toBeNull()
    // the handoff is finished: a new /sup-handoff-now starts another, and this session is not asked again
    await measure($, w, 60)
    expect(w.asks).toEqual([])
    expect(await handoffNow($, w)).not.toContain('вже триває')
  })

  test('a marker saying none: the clear flow, with the reason', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, 'new-session: none (start_session is not available in a terminal)')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`, 'clear'])
    expect(w.submits).toEqual([{ text: READ_DOC, asUser: true }])
    const why =
      'sup-handoff: нову сесію не запущено (start_session is not available in a terminal), тому контекст ' +
      `очищено і робота продовжується тут. Документ передачі: ${DOC}`
    expect(w.logs).toEqual([why])
    expect(w.hasFile(S_MARKER)).toBe(false)
  })

  // Never cleared: the new session may be running.
  test('a marker with no second line: no /clear, no resume line, and a report that the outcome is unclear', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, null)
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.ended).toEqual([])
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('незрозуміло')
    expect(w.logs[0]).toContain('список сесій')
    expect(w.logs[0]).toContain(DOC)
    expect(w.mark(OLD)?.pending).toBeNull()
    expect(w.hasFile(S_MARKER)).toBe(false)
  })

  test('a line it cannot read: no /clear and no resume line either', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, 'new-session: ??? started, I think')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs[0]).toContain('незрозуміло')
  })

  test('an id with trailing text is still the new session', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, 'new-session: local_abc123 (started)')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs).toEqual([CONTINUED])
  })

  test("the owner's own /clear with an unclear marker sends no resume line into the cleared context", async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, null)
    await owner($, w, 'clear', '')
    await flush(w)
    expect(w.submits).toEqual([])
    expect(w.logs.length).toBe(1)
    expect(w.logs[0]).toContain('незрозуміло')
  })

  test('/sup-handoff-now cancel writes the cancel file the skill checks, and says the new session will not start', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    // the reply promises only what holds: the cancel may come too late
    const said = await handoffNow($, w, 'cancel')
    expect(said).toContain('скасовано')
    expect(said).toContain('якщо сесію ще не запущено, її не запустять')
    expect(w.hasFile(S_CANCEL)).toBe(true)
    // the handoff turn sees the file and ends with none (cancelled): nothing is cleared or sent
    await writeSessionHandoff($, w, 'new-session: none (cancelled)')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs.at(-1)).toContain('робота лишається тут')
  })

  test('a cancel that came after the start: the marker is still read, and the report says the work went on there', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `<command-name>/sup-handoff</command-name>\n<command-args>${S_MARKER}</command-args>`)
    await handoffNow($, w, 'cancel')
    await w.clock.advance(5_000)
    await flush(w)
    w.writeFile(DOC, '# handoff\n', w.clock.now())
    w.writeFile(S_MARKER, `${DOC}\nnew-session: local_abc123\n`, w.clock.now())
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    const last = w.logs.at(-1) ?? ''
    expect(last).toContain('вже запущено')
    expect(last).toContain('local_abc123')
    expect(last).toContain(DOC)
    expect(w.hasFile(S_MARKER)).toBe(false)
    // quiet, as 4f says: not armed again
    expect(w.mark(OLD)?.isArmed).toBe(false)
    expect(w.mark(OLD)?.pending).toBeNull()
    await measure($, w, 70)
    expect(w.asks).toEqual([])
  })

  test('no second handoff is offered while a cancelled one still finishes its turn', async ($, on) => {
    const w = sessionWorld($, on)
    w.answers = ['Не зараз']
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `<command-name>/sup-handoff</command-name>\n<command-args>${S_MARKER}</command-args>`)
    await handoffNow($, w, 'cancel')
    await measure($, w, 80)
    // the cancel came too late: the turn started the new session, and its end must not ask
    w.writeFile(DOC, '# handoff' + String.fromCharCode(10), w.clock.now())
    w.writeFile(S_MARKER, [DOC, 'new-session: local_abc123', ''].join(String.fromCharCode(10)), w.clock.now())
    await turnEnd($, w, 't1')
    expect(w.asks).toEqual([])
  })

  test('a started-looking word that is not a local_ id is unclear: no clear, no resume, no "continued"', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, 'new-session: failed (tool refused)')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs[0]).toContain('незрозуміло')
    expect(w.logs[0]).not.toContain('продовжено в новій сесії')
  })

  test('a stale cancel file goes when the next handoff starts', async ($, on) => {
    const w = sessionWorld($, on)
    w.writeFile(S_CANCEL, '', NOW - MINUTE)
    await start($, w)
    await handoffNow($, w)
    expect(w.hasFile(S_CANCEL)).toBe(false)
  })

  test('the clear target writes no cancel file', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w)
    expect(await handoffNow($, w, 'cancel')).toBe('передачу скасовано.')
    expect(w.hasFile(S_CANCEL)).toBe(false)
  })

  test('a blank note writes no note file', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w, '   ')
    expect(w.hasFile(S_NOTE)).toBe(false)
  })

  test('the note goes to the skill through the note file and is removed with the marker', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    const note = '/sup-code-review src/search.ts ще коментар'
    expect(await handoffNow($, w, note)).toContain('нотатка')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(fileText(w, S_NOTE)).toBe(`${note}\n`)
    await writeSessionHandoff($, w, 'new-session: local_abc123')
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([])
    expect(w.hasFile(S_NOTE)).toBe(false)
  })

  test('a note that joins before the handoff turn starts is added to the note file', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w, 'перша')
    expect(await handoffNow($, w, 'друга')).toBe('додаю нотатку до передачі, що вже триває.')
    expect(fileText(w, S_NOTE)).toBe('перша\nдруга\n')
  })

  test('a note that joins after the handoff turn started is added, with a warning that it may be late', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await turnStart($, w, 't1', `<command-name>/sup-handoff</command-name>\n<command-args>${S_MARKER}</command-args>`)
    const said = await handoffNow($, w, 'пізня')
    expect(said).toContain('хід передачі вже почався')
    expect(fileText(w, S_NOTE)).toBe('пізня\n')
  })

  test('a stale note file from an earlier handoff is removed when a handoff starts without a note', async ($, on) => {
    const w = sessionWorld($, on)
    w.writeFile(S_NOTE, 'стара\n', NOW - MINUTE)
    await start($, w)
    await handoffNow($, w)
    expect(w.hasFile(S_NOTE)).toBe(false)
  })

  test('in the fallback the note stays in the resume line', async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w, 'ще коментар')
    await writeSessionHandoff($, w, 'new-session: none (refused)')
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([{ text: NOTE_45, asUser: true }])
    expect(w.hasFile(S_NOTE)).toBe(false)
  })

  test('the clear target writes no note file; the note rides in the resume line as before', async ($, on) => {
    const w = makeWorld($, on)
    await start($, w)
    await handoffNow($, w, 'ще коментар')
    expect(w.hasFile(S_NOTE)).toBe(false)
    expect(w.hasFile('production/session-state/handoff/old-1.note.txt')).toBe(false)
    await writeHandoff($, w)
    await turnEnd($, w, 't1')
    expect(w.submits).toEqual([{ text: NOTE_45, asUser: true }])
  })

  test('the automatic handoff counts down to a new session and hands off the same way', async ($, on) => {
    const w = sessionWorld($, on)
    setMode(w, 'always')
    await start($, w)
    await measure($, w, 45)
    const line = 'sup-handoff: контекст 45%. Передаю роботу в нову сесію за 30 с. Скасувати: /sup-handoff-now cancel'
    expect(w.toasts).toEqual([line])
    await wait(w, COUNTDOWN_MS)
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    await writeSessionHandoff($, w, 'new-session: local_abc123')
    await turnEnd($, w, 't1')
    expect(w.commands).toEqual([`sup-handoff ${S_MARKER}`])
    expect(w.submits).toEqual([])
    expect(w.logs).toEqual([line, CONTINUED])
  })

  test("the owner's own /clear after the session marker was written sends no resume line there", async ($, on) => {
    const w = sessionWorld($, on)
    await start($, w)
    await handoffNow($, w)
    await writeSessionHandoff($, w, 'new-session: local_abc123')
    await owner($, w, 'clear', '')
    await flush(w)
    expect(w.submits).toEqual([])
    expect(w.logs).toEqual([CONTINUED])
    expect(w.hasFile(S_MARKER)).toBe(false)
  })

  test('where the skill is not a listed command, the request names a new session', async ($, on) => {
    const w = sessionWorld($, on)
    w.commandList = ['clear']
    await start($, w)
    await handoffNow($, w)
    expect(w.submits).toEqual([
      {
        text: `Use the sup-handoff skill now with the argument ${S_MARKER}: the sup-handoff mod is handing this work to a new session.`,
        asUser: true,
      },
    ])
  })
})
