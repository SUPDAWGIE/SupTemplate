// The mod's pure decisions: threshold, re-ask, re-arm, wait windows, marker verdicts, the stored
// record, the resume text and the failure reports.
import { describe, expect, test } from 'claude-code/testing'
import {
  askAtAfterNotNow,
  buildMark,
  cancelText,
  configuredAskAt,
  decideMeasure,
  expiredText,
  failureAfterClear,
  failureBeforeClear,
  judgeMarker,
  lateness,
  markerPathFor,
  ownClearText,
  parseMarkerText,
  questionText,
  readMark,
  resumeText,
  switchRefusedText,
  switchedText,
  waitDeadline,
  wrongClearText,
} from '../hooks/flow'
import type { MeasureState, Pending, SessionMark } from '../hooks/flow'
import {
  DEFAULT_TARGET,
  TARGET_PATH,
  continuedText,
  fallbackText,
  unclearText,
  isSessionMarker,
  noteFileFor,
  parseNewSession,
  parseTarget,
  skillRequestText,
  targetCommandText,
  targetFile,
} from '../hooks/flow'
import {
  AUTO_MODE_PATH,
  autoCommandText,
  autoModeFile,
  countdownText,
  hasLiveRun,
  parseAutoMode,
  shouldAutoHandOff,
} from '../hooks/flow'

const ROOT = 'C:\\Work\\Sample'
const START = 1_000_000
const MINUTE = 60_000
const DOC = 'docs/tasks/demo/handoff-2026-10-20.md'

const idle = (over: Partial<MeasureState> = {}): MeasureState => ({
  askAt: 40,
  isArmed: true,
  isAsking: false,
  hasPending: false,
  hasSurface: true,
  ...over,
})

const pendingAt = (over: Partial<Pending> = {}): Pending => ({
  oldSessionId: 'old-1',
  markerPath: markerPathFor('old-1'),
  startedAt: START,
  writeTurnId: null,
  phase: 'writing',
  ...over,
})

describe('threshold', () => {
  test('the option defaults to 40, clamps to 0..100, and 0 turns the question off', () => {
    expect(configuredAskAt(undefined)).toBe(40)
    expect(configuredAskAt(Number.NaN)).toBe(40)
    expect(configuredAskAt(55)).toBe(55)
    expect(configuredAskAt(-5)).toBe(0)
    expect(configuredAskAt(140)).toBe(100)
    expect(decideMeasure(idle({ askAt: 0 }), 95).shouldAsk).toBe(false)
  })

  test('asks at the threshold and not below it', () => {
    expect(decideMeasure(idle(), 39).shouldAsk).toBe(false)
    expect(decideMeasure(idle(), 40).shouldAsk).toBe(true)
    expect(decideMeasure(idle(), 63).shouldAsk).toBe(true)
    expect(questionText(41.4)).toBe('Контекст 41%. Передати роботу в чистий контекст?')
  })

  test('a measure with no figure changes nothing', () => {
    expect(decideMeasure(idle({ isArmed: false }), undefined)).toEqual({ isArmed: false, shouldAsk: false })
  })

  test('after Не зараз the next question comes 10 points above the answered one', () => {
    const askAt = askAtAfterNotNow(41.4)
    expect(askAt).toBe(51)
    expect(decideMeasure(idle({ askAt }), 50).shouldAsk).toBe(false)
    expect(decideMeasure(idle({ askAt }), 51).shouldAsk).toBe(true)
  })
})

describe('re-arming', () => {
  test('a disarmed session is not asked by a measure at or above the threshold', () => {
    expect(decideMeasure(idle({ isArmed: false }), 45)).toEqual({ isArmed: false, shouldAsk: false })
  })

  test('only a measure below the threshold re-arms, and the next one above asks', () => {
    const low = decideMeasure(idle({ isArmed: false }), 12)
    expect(low).toEqual({ isArmed: true, shouldAsk: false })
    expect(decideMeasure(idle({ isArmed: low.isArmed }), 45).shouldAsk).toBe(true)
  })

  test('a pending handoff keeps the session disarmed even below the threshold', () => {
    expect(decideMeasure(idle({ isArmed: false, hasPending: true }), 10)).toEqual({ isArmed: false, shouldAsk: false })
  })
})

describe('when not to ask', () => {
  test('never while a handoff is pending', () => {
    expect(decideMeasure(idle({ hasPending: true }), 80).shouldAsk).toBe(false)
  })

  test('never twice at once', () => {
    expect(decideMeasure(idle({ isAsking: true }), 80).shouldAsk).toBe(false)
  })

  test('never without a surface someone sees', () => {
    expect(decideMeasure(idle({ hasSurface: false }), 80).shouldAsk).toBe(false)
  })
})

describe('the wait window', () => {
  test('C6: an hour for the handoff turn to start, then 15 minutes from its start', () => {
    const queued = pendingAt()
    expect(waitDeadline(queued)).toBe(START + 60 * MINUTE)
    expect(lateness(queued, START + 59 * MINUTE)).toBeNull()
    expect(lateness(queued, START + 60 * MINUTE)).toBe('start')
    const started = pendingAt({ writeTurnId: 't1', writeStartedAt: START + 30 * MINUTE })
    expect(waitDeadline(started)).toBe(START + 45 * MINUTE)
    expect(lateness(started, START + 44 * MINUTE)).toBeNull()
    expect(lateness(started, START + 45 * MINUTE)).toBe('turn')
  })
})

describe('marker', () => {
  test('lives under production/session-state/handoff, named by the old session id', () => {
    expect(markerPathFor('7f3a')).toBe('production/session-state/handoff/7f3a.path')
  })

  test('reads one repo-relative path, whatever quoting or separators it came with', () => {
    expect(parseMarkerText(DOC + '\n', ROOT)).toBe(DOC)
    expect(parseMarkerText('\uFEFF  `docs\\tasks\\demo\\handoff-2026-10-20.md`  \r\n', ROOT)).toBe(DOC)
    expect(parseMarkerText('"./' + DOC + '"', ROOT)).toBe(DOC)
    expect(parseMarkerText('\n\n' + DOC + '\nignored second line', ROOT)).toBe(DOC)
    expect(parseMarkerText('C:/Work/Sample/' + DOC, ROOT)).toBe(DOC)
    expect(parseMarkerText('c:\\work\\sample\\docs\\a.md', ROOT)).toBe('docs/a.md')
  })

  test('refuses an empty marker and a path outside the repository', () => {
    expect(parseMarkerText('', ROOT)).toBeUndefined()
    expect(parseMarkerText('   \n', ROOT)).toBeUndefined()
    expect(parseMarkerText('C:/elsewhere/a.md', ROOT)).toBeUndefined()
    expect(parseMarkerText('../outside.md', ROOT)).toBeUndefined()
    expect(parseMarkerText('docs/../../outside.md', ROOT)).toBeUndefined()
  })

  test('missing', () => {
    expect(judgeMarker({}, START, ROOT)).toEqual({ kind: 'missing' })
  })

  test('older than the start of the handoff', () => {
    const facts = { markerMtimeMs: START - 60_000, markerText: DOC, targetMtimeMs: START + 10 }
    expect(judgeMarker(facts, START, ROOT)).toEqual({ kind: 'stale' })
  })

  test('fresh, naming a handoff written during the handoff', () => {
    const facts = { markerMtimeMs: START + 5_000, markerText: DOC + '\n', targetMtimeMs: START + 4_000 }
    expect(judgeMarker(facts, START, ROOT)).toEqual({ kind: 'ready', path: DOC })
  })

  test('a second of file-system rounding is not counted as older', () => {
    const facts = { markerMtimeMs: START - 500, markerText: DOC, targetMtimeMs: START - 400 }
    expect(judgeMarker(facts, START, ROOT)).toEqual({ kind: 'ready', path: DOC })
    expect(judgeMarker({ ...facts, markerMtimeMs: START - 1_500 }, START, ROOT)).toEqual({ kind: 'stale' })
  })

  test('fresh but empty, outside the repository, naming a missing or an old file', () => {
    const fresh = START + 5_000
    expect(judgeMarker({ markerMtimeMs: fresh, markerText: ' \n' }, START, ROOT)).toEqual({ kind: 'empty' })
    expect(judgeMarker({ markerMtimeMs: fresh, markerText: '../x.md' }, START, ROOT)).toEqual({ kind: 'bad-path', text: '../x.md' })
    expect(judgeMarker({ markerMtimeMs: fresh, markerText: DOC }, START, ROOT)).toEqual({ kind: 'target-missing', path: DOC })
    expect(judgeMarker({ markerMtimeMs: fresh, markerText: DOC, targetMtimeMs: START - 60_000 }, START, ROOT)).toEqual({
      kind: 'target-stale',
      path: DOC,
    })
  })
})

describe('failure reports', () => {
  const marker = markerPathFor('7f3a')

  test('C2, C4: a cancel says what happened, that the context was not cleared, and names doc and marker', () => {
    expect(cancelText({ kind: 'missing' }, null, marker)).toBe(
      `Передачу скасовано: хід /sup-handoff завершився без маркера. Контекст не очищено. Документ передачі не названо. Маркер: ${marker}`,
    )
    expect(cancelText({ kind: 'target-missing', path: DOC }, null, marker)).toBe(
      `Передачу скасовано: маркер вказує на файл, якого немає. Контекст не очищено. Документ: ${DOC}. Маркер: ${marker}`,
    )
    expect(cancelText({ kind: 'target-stale', path: DOC }, null, marker)).toContain(`не оновлено під час передачі. Контекст не очищено. Документ: ${DOC}`)
    expect(cancelText({ kind: 'stale' }, null, marker)).toContain('старіший')
    expect(cancelText({ kind: 'bad-path', text: '../x.md' }, null, marker)).toContain('не містить шляху всередині репозиторію (../x.md)')
  })

  test('C6: a late cancel says which wait ran out', () => {
    expect(cancelText({ kind: 'missing' }, 'start', marker)).toContain('хід /sup-handoff не почався за 60 хвилин')
    expect(cancelText({ kind: 'missing' }, 'turn', marker)).toContain('маркер не з’явився за 15 хвилин від початку ходу')
    expect(cancelText({ kind: 'empty' }, 'turn', marker)).toContain('маркер порожній (минуло 15 хвилин від початку ходу)')
  })

  test('C3, C4: a failure after /clear carries the whole resume line, note included', () => {
    const resume = resumeText(DOC, 'ще коментар')
    const text = failureAfterClear('продовження відхилено (a hook)', resume)
    expect(text).toContain('контекст уже очищено')
    expect(text).toContain(`Read ${DOC} and continue the work.`)
    expect(text).toContain("The owner's note, sent with /sup-handoff-now: ще коментар")
  })

  test('C3, C4: a failure before /clear names the doc when known and the marker', () => {
    expect(failureBeforeClear('запит відхилено', undefined, marker)).toBe(
      `Передача не завершилась: запит відхилено. Контекст не очищено. Документ передачі ще не записано. Маркер: ${marker}`,
    )
    expect(failureBeforeClear('/clear не виконано', DOC, marker)).toContain(`Документ: ${DOC}`)
  })

  test('C5: an expired or switched handoff names its doc and marker; switch reports name both sessions', () => {
    const p = pendingAt({ handoffPath: DOC, phase: 'clearing' })
    expect(expiredText(p)).toContain('вікно очікування минуло')
    expect(expiredText(p)).toContain(`Документ: ${DOC}`)
    const switched = switchedText(p, 'conv-b')
    expect(switched).toContain('перед /clear відкрита інша сесія (conv-b), а не передана (old-1)')
    expect(switched).toContain('/clear не виконано')
    expect(switched).toContain(`Документ: ${DOC}`)
    expect(switched).toContain(`Маркер: ${p.markerPath}`)
    const wrong = wrongClearText(p, 'conv-b')
    expect(wrong).toContain('завершив іншу сесію (conv-b), а не передану (old-1)')
    expect(wrong).toContain('/resume conv-b')
    expect(wrong).toContain(`Документ: ${DOC}`)
  })

  test('C5: a /clear of the owner\'s that ended the handoff is reported plainly, with the way back to that conversation', () => {
    const p = pendingAt()
    const text = ownClearText({ kind: 'missing' }, p)
    expect(text).toContain('ваш власний /clear')
    expect(text).toContain('/resume old-1')
    expect(text).not.toContain('Контекст не очищено')
    expect(switchRefusedText('resume')).toContain('/sup-handoff-now cancel')
  })
})

describe('the stored record', () => {
  test('C8: what save() builds reads back unchanged through the loader', () => {
    const mark: SessionMark = {
      askAt: 51,
      base: 40,
      isArmed: false,
      pending: pendingAt({ writeTurnId: 't1', writeStartedAt: START + 10, phase: 'clearing', handoffPath: DOC }),
      at: START + 20,
    }
    const stored = JSON.parse(JSON.stringify(buildMark(mark)))
    expect(readMark(stored)).toEqual(mark)
    expect(readMark(JSON.parse(JSON.stringify(buildMark({ ...mark, pending: null }))))).toEqual({ ...mark, pending: null })
  })

  test('C8: the loader refuses a record of another shape', () => {
    expect(readMark(undefined)).toBeUndefined()
    expect(readMark({ askAt: 40, isArmed: true, pending: null, at: 1 })).toBeUndefined()
    expect(readMark({ askAt: 40, base: 40, isArmed: true, pending: { phase: 'writing' }, at: 1 })).toBeUndefined()
    expect(readMark({ askAt: 40, base: 40, isArmed: true, pending: pendingAt({ phase: 'done' as never }), at: 1 })).toBeUndefined()
  })

  test("the owner's note survives the store; a note that is not text is refused", () => {
    const mark: SessionMark = { askAt: 40, base: 40, isArmed: false, pending: pendingAt({ note: 'мої коменти' }), at: START }
    expect(readMark(JSON.parse(JSON.stringify(buildMark(mark))))).toEqual(mark)
    expect(readMark({ ...mark, pending: pendingAt({ note: 5 as never }) })).toBeUndefined()
  })
})

describe('resume text', () => {
  test('one line: read the handoff and go on', () => {
    expect(resumeText(DOC)).toBe(`Read ${DOC} and continue the work.`)
  })

  test("the owner's note comes last, after the read step, so the text never starts with /", () => {
    const note = '/sup-code-review src/search.ts мої коменти по зробленій роботі'
    const lines = resumeText(DOC, note).split('\n')
    expect(lines).toEqual([
      `Read ${DOC} and continue the work.`,
      `The owner's note, sent with /sup-handoff-now: ${note}`,
    ])
  })

  test('an empty or blank note adds no line', () => {
    expect(resumeText(DOC, '')).toBe(`Read ${DOC} and continue the work.`)
    expect(resumeText(DOC, '   ')).toBe(`Read ${DOC} and continue the work.`)
    expect(resumeText(DOC, undefined)).toBe(`Read ${DOC} and continue the work.`)
  })
})

describe('the auto-handoff mode', () => {
  test('lives in one file under production/session-state/handoff', () => {
    expect(AUTO_MODE_PATH).toBe('production/session-state/handoff/auto-mode.json')
  })

  test('the file reads as its mode', () => {
    expect(parseAutoMode('{ "mode": "always", "at": 1 }')).toBe('always')
    expect(parseAutoMode('{"mode":"autopilot","at":1}')).toBe('autopilot')
    expect(parseAutoMode('{"mode":"off","at":1}')).toBe('off')
    expect(parseAutoMode('﻿{"mode":"always","at":1}\n')).toBe('always')
  })

  test('a missing, unreadable, invalid or unknown mode reads as off', () => {
    expect(parseAutoMode(undefined)).toBe('off')
    expect(parseAutoMode('')).toBe('off')
    expect(parseAutoMode('not json')).toBe('off')
    expect(parseAutoMode('null')).toBe('off')
    expect(parseAutoMode('["always"]')).toBe('off')
    expect(parseAutoMode('"always"')).toBe('off')
    expect(parseAutoMode('{}')).toBe('off')
    expect(parseAutoMode('{"mode":"sometimes","at":1}')).toBe('off')
    expect(parseAutoMode('{"mode":"ALWAYS","at":1}')).toBe('off')
    expect(parseAutoMode('{"mode":"constructor","at":1}')).toBe('off')
    expect(parseAutoMode('{"mode":3,"at":1}')).toBe('off')
  })

  test('what the command writes is { mode, at } and reads back', () => {
    for (const mode of ['off', 'autopilot', 'always'] as const) {
      const text = autoModeFile(mode, START)
      expect(JSON.parse(text)).toEqual({ mode, at: START })
      expect(parseAutoMode(text)).toBe(mode)
    }
  })

  test('off and an inapplicable autopilot ask; always and autopilot with a live run hand off', () => {
    expect(shouldAutoHandOff('off', true)).toBe(false)
    expect(shouldAutoHandOff('off', false)).toBe(false)
    expect(shouldAutoHandOff('autopilot', false)).toBe(false)
    expect(shouldAutoHandOff('autopilot', true)).toBe(true)
    expect(shouldAutoHandOff('always', false)).toBe(true)
  })

  test('the countdown line', () => {
    expect(countdownText(45.4)).toBe(
      'sup-handoff: контекст 45%. Передаю роботу в чистий контекст за 30 с. Скасувати: /sup-handoff-now cancel',
    )
  })
})

describe('a live AutoPilot run of this session', () => {
  const entry = (over: Record<string, unknown> = {}) => ({
    runId: 'demo--20261022T100000--ab12',
    slug: 'demo',
    title: 'Demo',
    status: 'active',
    startedAt: '2026-10-22T13:00:00+03:00',
    updatedAt: '2026-10-22T13:05:00+03:00',
    finishedAt: null,
    sessionId: 'old-1',
    state: 'runs/demo--20261022T100000--ab12/state.js',
    ...over,
  })
  const registry = (...runs: unknown[]) => `window.REGISTRY =\n${JSON.stringify({ runs }, null, 2)}\n`

  test('an unfinished entry with this session id is live', () => {
    expect(hasLiveRun(registry(entry()), 'old-1')).toBe(true)
    expect(hasLiveRun(registry(entry({ finishedAt: undefined })), 'old-1')).toBe(true)
    expect(hasLiveRun(`﻿${registry(entry())};`, 'old-1')).toBe(true)
    expect(hasLiveRun(registry(entry({ sessionId: 'x' }), entry()), 'old-1')).toBe(true)
  })

  test("a finished run, another session's run or a run with no session is not", () => {
    const finished = entry({ status: 'finished', finishedAt: '2026-10-22T14:00:00+03:00' })
    expect(hasLiveRun(registry(finished), 'old-1')).toBe(false)
    expect(hasLiveRun(registry(entry({ sessionId: 'other-9' })), 'old-1')).toBe(false)
    expect(hasLiveRun(registry(entry({ sessionId: undefined })), 'old-1')).toBe(false)
    expect(hasLiveRun(registry(entry({ sessionId: null })), '')).toBe(false)
  })

  test('a registry that is empty, missing its run list or does not parse has no live run', () => {
    expect(hasLiveRun(registry(), 'old-1')).toBe(false)
    expect(hasLiveRun('', 'old-1')).toBe(false)
    expect(hasLiveRun('window.REGISTRY = {"runs": [', 'old-1')).toBe(false)
    expect(hasLiveRun('window.REGISTRY = {}', 'old-1')).toBe(false)
  })
})

describe('/sup-handoff-auto answers', () => {
  test('each mode, set, in plain words', () => {
    expect(autoCommandText('always', undefined)).toContain('завжди')
    expect(autoCommandText('autopilot', undefined)).toContain('під час автопілота')
    expect(autoCommandText('off', undefined)).toContain('вимкнено')
  })
})

describe('the handoff target', () => {
  test('lives in its own file beside the auto mode, and session is the default', () => {
    expect(TARGET_PATH).toBe('production/session-state/handoff/target.json')
    expect(DEFAULT_TARGET).toBe('session')
  })

  test('the file reads as its target', () => {
    expect(parseTarget('{"target":"clear","at":1}')).toBe('clear')
    expect(parseTarget('{ "target": "session", "at": 1 }')).toBe('session')
    expect(parseTarget('\uFEFF{"target":"clear","at":1}\n')).toBe('clear')
  })

  test('a missing, unreadable, invalid or unknown target reads as session', () => {
    for (const bad of [undefined, '', 'not json', 'null', '["clear"]', '"clear"', '{}', '{"target":"CLEAR"}', '{"target":"both"}', '{"target":1}', '{"mode":"clear"}']) {
      expect(parseTarget(bad), String(bad)).toBe('session')
    }
  })

  test('what the command writes is { target, at } and reads back', () => {
    for (const target of ['session', 'clear'] as const) {
      const text = targetFile(target, START)
      expect(JSON.parse(text)).toEqual({ target, at: START })
      expect(parseTarget(text)).toBe(target)
    }
  })

  test('the command answers in plain words', () => {
    expect(targetCommandText('session', undefined)).toContain('у нову сесію')
    expect(targetCommandText('clear', undefined)).toContain('очищенням контексту')
    expect(targetCommandText(undefined, undefined)).toContain('у нову сесію')
    expect(targetCommandText(undefined, 'clear')).toContain('Змінити: /sup-handoff-target session | clear.')
  })
})

describe('the marker per target', () => {
  test('session asks for a new session in the marker name; clear keeps the old name', () => {
    expect(markerPathFor('old-1', 'session')).toBe('production/session-state/handoff/old-1.session.path')
    expect(markerPathFor('old-1', 'clear')).toBe('production/session-state/handoff/old-1.path')
    expect(isSessionMarker(markerPathFor('old-1', 'session'))).toBe(true)
    expect(isSessionMarker(markerPathFor('old-1', 'clear'))).toBe(false)
  })

  test("the note file sits beside the marker, under the session's id", () => {
    expect(noteFileFor('old-1')).toBe('production/session-state/handoff/old-1.note.txt')
  })

  test('the skill request names where the work goes', () => {
    expect(skillRequestText(markerPathFor('old-1', 'session'))).toContain('to a new session.')
    expect(skillRequestText(markerPathFor('old-1', 'clear'))).toContain('to a fresh context.')
  })

  test('the session marker still reads its path from line 1, with line 2 present', () => {
    expect(parseMarkerText(`${DOC}\nnew-session: local_abc123\n`, ROOT)).toBe(DOC)
  })
})

describe('the new-session line', () => {
  test('names the new session', () => {
    expect(parseNewSession(`${DOC}\nnew-session: local_abc123\n`)).toEqual({ kind: 'started', id: 'local_abc123' })
    expect(parseNewSession(`${DOC}\r\n\r\n  New-Session:local_9f-x  \r\n`)).toEqual({ kind: 'started', id: 'local_9f-x' })
    expect(parseNewSession(`${DOC}\n\`new-session: local_abc123\`\n`)).toEqual({ kind: 'started', id: 'local_abc123' })
  })

  test('none carries its reason', () => {
    expect(parseNewSession(`${DOC}\nnew-session: none (start_session refused)\n`)).toEqual({ kind: 'none', reason: 'start_session refused' })
    expect(parseNewSession(`${DOC}\nnew-session: none\n`)).toEqual({ kind: 'none', reason: 'причину не названо' })
  })

  test('an id with trailing text after a separator is still the id', () => {
    expect(parseNewSession(`${DOC}\nnew-session: local_ab12 (started)\n`)).toEqual({ kind: 'started', id: 'local_ab12' })
    expect(parseNewSession(`${DOC}\nnew-session: local_ab12 - started\n`)).toEqual({ kind: 'started', id: 'local_ab12' })
    expect(parseNewSession(`${DOC}\nnew-session: local_ab12, title Demo 2\n`)).toEqual({ kind: 'started', id: 'local_ab12' })
  })

  test('no line, the line on line 1, or a value that is not an id is unclear, never none', () => {
    // Only an explicit none may clear: anything else could hide a new session that is running.
    expect(parseNewSession(`${DOC}\n`).kind).toBe('unclear')
    expect(parseNewSession('new-session: local_abc123\n').kind).toBe('unclear')
    expect(parseNewSession(`${DOC}\nnew-session: local abc 123\n`).kind).toBe('unclear')
    expect(parseNewSession(`${DOC}\nnew-session:\n`).kind).toBe('unclear')
    expect(parseNewSession(`${DOC}\nnew-session: ??? (started)\n`).kind).toBe('unclear')
  })
})

describe('session target reports', () => {
  test('the continued report names the new session and the doc, and that this one stays for reading', () => {
    const text = continuedText('local_abc123', DOC)
    expect(text).toContain('local_abc123')
    expect(text).toContain(DOC)
    expect(text).toContain('для читання')
  })

  test('the fallback report says why the context was cleared', () => {
    const text = fallbackText('refused', DOC)
    expect(text).toContain('(refused)')
    expect(text).toContain('контекст очищено')
    expect(text).toContain(DOC)
  })

  test('a stored handoff with a fallback reason reads back; one that is not text is refused', () => {
    const mark = buildMark({ askAt: 40, base: 40, isArmed: false, pending: pendingAt({ fallbackReason: 'refused' }), at: START })
    expect(readMark(JSON.parse(JSON.stringify(mark)))).toEqual(mark)
    expect(readMark({ ...mark, pending: { ...mark.pending, fallbackReason: 3 } })).toBeUndefined()
  })

  test('the question and countdown name the target', () => {
    expect(questionText(45, 'session')).toBe('Контекст 45%. Передати роботу в нову сесію?')
    expect(questionText(45, 'clear')).toBe('Контекст 45%. Передати роботу в чистий контекст?')
    expect(countdownText(45, 'session')).toBe(
      'sup-handoff: контекст 45%. Передаю роботу в нову сесію за 30 с. Скасувати: /sup-handoff-now cancel',
    )
  })
})

describe('the new-session id form', () => {
  test('only a local_ id is a started session, whatever follows it', () => {
    for (const word of ['failed (tool refused)', 'cancelled (owner)', 'null', 'session-1', 'started', 'local_', 'local_ab_12', 'LOCAL_ab12']) {
      expect(parseNewSession(`${DOC}\nnew-session: ${word}\n`).kind, word).toBe('unclear')
    }
    expect(parseNewSession(`${DOC}\nnew-session: local_9f-X2 (started)\n`)).toEqual({ kind: 'started', id: 'local_9f-X2' })
  })

  test('the unclear report ends with how to resume here', () => {
    expect(unclearText('x', DOC)).toMatch(/«продовжуй».*$/)
  })
})
