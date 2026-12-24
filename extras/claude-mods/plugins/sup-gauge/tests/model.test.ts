// The gauge's rules with no engine: the colour thresholds, how a figure is read and rounded, the
// words of the line, the cache countdown, the terminal rule, the command's arguments and the
// stored values. Expected texts are written out here, not computed by the functions under test.
import { describe, expect, test } from 'claude-code/testing'

import {
  configuredCacheMinutes,
  contextLevel,
  figuresOf,
  gaugeText,
  hasStatusLine,
  isStaleMark,
  limitLevel,
  minutesToCold,
  parseCommand,
  placementFor,
  readTurnMark,
  replyText,
  turnKey,
  warmedCache,
} from '../hooks/model'

const YELLOW = '\u{1F7E1}'
const RED = '\u{1F534}'
const MINUTE = 60_000
const DAY = 24 * 60 * MINUTE

const usage = (context: number | undefined, limits: { kind: string; percentUsed: unknown }[]) => ({
  startedAt: 0,
  context: context === undefined ? { window: 1_000_000 } : { tokens: context * 10_000, window: 1_000_000, percent: context },
  rateLimits: limits,
})

describe('the colour thresholds', () => {
  test('the context warns at 40 and turns red at 60', () => {
    expect(contextLevel(0)).toBe('ok')
    expect(contextLevel(39)).toBe('ok')
    expect(contextLevel(40)).toBe('warn')
    expect(contextLevel(59)).toBe('warn')
    expect(contextLevel(60)).toBe('red')
    expect(contextLevel(100)).toBe('red')
  })

  test('a limit warns at 70 and turns red at 90', () => {
    expect(limitLevel(0)).toBe('ok')
    expect(limitLevel(69)).toBe('ok')
    expect(limitLevel(70)).toBe('warn')
    expect(limitLevel(89)).toBe('warn')
    expect(limitLevel(90)).toBe('red')
    expect(limitLevel(100)).toBe('red')
  })

  test('the level follows the rounded figure the line shows, so number and colour agree', () => {
    expect(contextLevel(39.4)).toBe('ok')
    expect(contextLevel(39.5)).toBe('warn')
    expect(contextLevel(59.5)).toBe('red')
    expect(limitLevel(69.4)).toBe('ok')
    expect(limitLevel(69.5)).toBe('warn')
    expect(limitLevel(89.5)).toBe('red')
  })
})

describe('reading the usage figures', () => {
  test('takes the context percent and the five-hour and seven-day windows, rounded', () => {
    const figures = figuresOf(
      usage(45, [
        { kind: 'five_hour', percentUsed: 32.4 },
        { kind: 'seven_day', percentUsed: 12.6 },
      ]),
    )
    expect(figures).toEqual({ context: 45, fiveHour: 32, sevenDay: 13 })
  })

  test('leaves out what the engine does not have, never zeroing it', () => {
    expect(figuresOf(usage(undefined, []))).toEqual({})
    expect(figuresOf(usage(7, []))).toEqual({ context: 7 })
    expect(figuresOf(usage(undefined, [{ kind: 'seven_day', percentUsed: 0 }]))).toEqual({ sevenDay: 0 })
  })

  test('ignores other windows, such as a gateway spend limit', () => {
    const figures = figuresOf(
      usage(undefined, [
        { kind: 'spend_limit', percentUsed: 99 },
        { kind: 'five_hour', percentUsed: 20 },
      ]),
    )
    expect(figures).toEqual({ fiveHour: 20 })
  })

  test('takes the higher of two readings of one window, in whichever order they come', () => {
    const lowFirst = usage(undefined, [
      { kind: 'five_hour', percentUsed: 20 },
      { kind: 'five_hour', percentUsed: 31 },
    ])
    const highFirst = usage(undefined, [
      { kind: 'seven_day', percentUsed: 44 },
      { kind: 'seven_day', percentUsed: 9 },
    ])
    expect(figuresOf(lowFirst)).toEqual({ fiveHour: 31 })
    expect(figuresOf(highFirst)).toEqual({ sevenDay: 44 })
  })

  test('keeps a figure inside 0 to 100 and drops anything that is no number', () => {
    const figures = figuresOf(
      usage(130, [
        { kind: 'five_hour', percentUsed: -4 },
        { kind: 'seven_day', percentUsed: Number.NaN },
      ]),
    )
    expect(figures).toEqual({ context: 100, fiveHour: 0 })
    expect(figuresOf(usage(undefined, [{ kind: 'five_hour', percentUsed: '40' }]))).toEqual({})
  })

  test('survives a usage object of the wrong shape, and still reads a good one after it', () => {
    expect(figuresOf(undefined)).toEqual({})
    expect(figuresOf(null)).toEqual({})
    expect(figuresOf('usage')).toEqual({})
    expect(figuresOf({ context: 5, rateLimits: 'many' })).toEqual({})
    expect(figuresOf({ context: { percent: 'x' }, rateLimits: [null, 3, { kind: 'five_hour' }] })).toEqual({})
    expect(figuresOf(usage(8, [{ kind: 'seven_day', percentUsed: 4 }]))).toEqual({ context: 8, sevenDay: 4 })
  })
})

describe('the words of the line', () => {
  test('a calm session shows plain figures with no marker', () => {
    expect(gaugeText({ context: 12, fiveHour: 30, sevenDay: 8 }, 55)).toBe('Контекст 12% · 5 год 30% · 7 дн 8% · кеш 55 хв')
  })

  test('a warning is a yellow circle after the figure, red a red one', () => {
    expect(gaugeText({ context: 63, fiveHour: 72, sevenDay: 91 }, 41)).toBe(
      `Контекст 63% ${RED} · 5 год 72% ${YELLOW} · 7 дн 91% ${RED} · кеш 41 хв`,
    )
    expect(gaugeText({ context: 45, fiveHour: 69, sevenDay: 70 }, undefined)).toBe(
      `Контекст 45% ${YELLOW} · 5 год 69% · 7 дн 70% ${YELLOW}`,
    )
  })

  test('a cold cache is said in words and carries no marker', () => {
    expect(gaugeText({ context: 10 }, 0)).toBe('Контекст 10% · кеш холодний')
  })

  test('a segment with no figure is left out, and a line with no figure at all is no line', () => {
    expect(gaugeText({ fiveHour: 30, sevenDay: 8 }, undefined)).toBe('5 год 30% · 7 дн 8%')
    expect(gaugeText({ context: 5, sevenDay: 8 }, undefined)).toBe('Контекст 5% · 7 дн 8%')
    expect(gaugeText({}, 12)).toBe('кеш 12 хв')
    expect(gaugeText({}, undefined)).toBeUndefined()
  })

  test('uses plain spaces and no control or format character, which text sanitizing could drop', () => {
    const text = gaugeText({ context: 63, fiveHour: 72, sevenDay: 91 }, 41)
    expect(text).toBeDefined()
    expect(/\p{Zs}/u.test((text ?? '').replace(/ /g, ''))).toBe(false)
    expect(/[\p{Cc}\p{Cf}]/u.test(text ?? '')).toBe(false)
  })
})

describe('the cache countdown', () => {
  const T0 = 5_000_000

  test('is unknown until a turn has ended, and known from then on', () => {
    expect(minutesToCold(undefined, T0, 60)).toBeUndefined()
    expect(minutesToCold(T0, T0, 60)).toBe(60)
  })

  test('counts whole minutes, rounding up, so it never says zero before it is cold', () => {
    expect(minutesToCold(T0, T0, 60)).toBe(60)
    expect(minutesToCold(T0, T0 + 30_000, 60)).toBe(60)
    expect(minutesToCold(T0, T0 + MINUTE, 60)).toBe(59)
    expect(minutesToCold(T0, T0 + 20 * MINUTE, 60)).toBe(40)
    expect(minutesToCold(T0, T0 + 59 * MINUTE + 1_000, 60)).toBe(1)
  })

  test('is cold at the lifetime and after it', () => {
    expect(minutesToCold(T0, T0 + 60 * MINUTE, 60)).toBe(0)
    expect(minutesToCold(T0, T0 + 61 * MINUTE, 60)).toBe(0)
    expect(minutesToCold(T0, T0 + 5 * MINUTE, 5)).toBe(0)
    expect(minutesToCold(T0, T0 + 2 * MINUTE, 5)).toBe(3)
  })

  test('a clock that stepped back counts as a turn that just ended', () => {
    expect(minutesToCold(T0, T0 - 10 * MINUTE, 60)).toBe(60)
  })
})

describe('which turns warm the cache', () => {
  test('an answer, an interruption and a refusal reached the model, response or not', () => {
    expect(warmedCache('answer', true)).toBe(true)
    expect(warmedCache('answer', false)).toBe(true)
    expect(warmedCache('aborted', false)).toBe(true)
    expect(warmedCache('refusal', false)).toBe(true)
  })

  test('a turn that ended on an error counts only if some response came back', () => {
    expect(warmedCache('error', false)).toBe(false)
    expect(warmedCache('error', true)).toBe(true)
  })
})

describe('the terminal rule', () => {
  test('a status line in the settings is a command with something to run, and nothing else is', () => {
    const cases: [unknown, boolean][] = [
      [{ statusLine: { type: 'command', command: 'bash ~/.claude/statusline-command.sh' } }, true],
      [{ statusLine: { command: 'echo hi' } }, true],
      [{}, false],
      [{ statusLine: null }, false],
      [{ statusLine: {} }, false],
      [{ statusLine: { type: 'command' } }, false],
      [{ statusLine: { type: 'command', command: '   ' } }, false],
      [{ statusLine: { type: 'command', command: 42 } }, false],
      [{ statusLine: 'bash x.sh' }, false],
      [undefined, false],
      [null, false],
      ['settings', false],
    ]
    for (const [settings, expected] of cases) expect(hasStatusLine(settings), JSON.stringify(settings)).toBe(expected)
  })

  test('the app draws always, a terminal only without a status line of its own, nothing else draws', () => {
    const cases: [string[], boolean, string][] = [
      [['desktop'], false, 'draw'],
      [['desktop'], true, 'draw'],
      [['terminal'], false, 'draw'],
      [['terminal'], true, 'statusline'],
      [[], false, 'no-surface'],
      [['mobile'], false, 'no-surface'],
      [['vscode', 'mobile'], false, 'no-surface'],
      [['vscode', 'mobile'], true, 'no-surface'],
    ]
    for (const [surfaces, hasLine, expected] of cases) {
      expect(placementFor(surfaces, hasLine), `${surfaces.join('+') || 'none'} / status line ${hasLine}`).toBe(expected)
    }
  })

  test('a terminal that shares the session keeps the rule, so its own line is never doubled', () => {
    const cases: [string[], boolean, string][] = [
      [['terminal', 'desktop'], true, 'statusline'],
      [['terminal', 'desktop'], false, 'draw'],
      [['terminal', 'mobile'], false, 'draw'],
      [['terminal', 'mobile'], true, 'statusline'],
      [['desktop', 'mobile'], true, 'draw'],
    ]
    for (const [surfaces, hasLine, expected] of cases) {
      expect(placementFor(surfaces, hasLine), `${surfaces.join('+')} / status line ${hasLine}`).toBe(expected)
    }
  })
})

describe('the /sup-gauge arguments', () => {
  test('on and off, in English or Ukrainian, any case', () => {
    expect(parseCommand('on')).toEqual({ kind: 'on' })
    expect(parseCommand('  OFF ')).toEqual({ kind: 'off' })
    expect(parseCommand('увімкнути')).toEqual({ kind: 'on' })
    expect(parseCommand('Вимкнути')).toEqual({ kind: 'off' })
  })

  test('no argument, or status, shows the state', () => {
    expect(parseCommand('')).toEqual({ kind: 'show' })
    expect(parseCommand('   ')).toEqual({ kind: 'show' })
    expect(parseCommand('status')).toEqual({ kind: 'show' })
  })

  test('anything else is a mistake and changes nothing', () => {
    expect(parseCommand('toggle')).toEqual({ kind: 'usage' })
    expect(parseCommand('on please')).toEqual({ kind: 'usage' })
    expect(parseCommand('off now')).toEqual({ kind: 'usage' })
    expect(parseCommand('on')).toEqual({ kind: 'on' })
  })
})

describe('what /sup-gauge answers', () => {
  const line = 'Контекст 45% · 5 год 32%'

  test('on and show say where the line is, or why it is not', () => {
    expect(replyText({ kind: 'on' }, { kind: 'shown', text: line })).toBe(
      'Датчик увімкнено на цій машині. У рядку стану зараз: «Контекст 45% · 5 год 32%»',
    )
    expect(replyText({ kind: 'show' }, { kind: 'no-data' })).toBe(
      'Датчик увімкнено на цій машині. Даних ще немає: вони з’являться після першої відповіді Claude.',
    )
    expect(replyText({ kind: 'on' }, { kind: 'statusline' })).toBe(
      'Датчик увімкнено на цій машині. Тут його не видно: у налаштуваннях є statusLine, а в терміналі датчик малюється лише без нього. У застосунку Claude він показується завжди.',
    )
    expect(replyText({ kind: 'show' }, { kind: 'no-surface' })).toBe(
      'Датчик увімкнено на цій машині. Тут його не видно: сесія зараз ніде не відображається (ні в терміналі, ні в застосунку Claude).',
    )
  })

  test('off, and show while it is off, say it is off and how to turn it on', () => {
    const off = 'Датчик вимкнено на цій машині. /sup-gauge on вмикає його знову.'
    expect(replyText({ kind: 'off' }, { kind: 'off' })).toBe(off)
    expect(replyText({ kind: 'show' }, { kind: 'off' })).toBe(off)
  })

  test('a mistake gets the usage, whatever the state', () => {
    expect(replyText({ kind: 'usage' }, { kind: 'off' })).toBe(
      'Використання: /sup-gauge on вмикає датчик, /sup-gauge off вимикає його, /sup-gauge без аргументів показує стан. Перемикач діє для всіх сесій на цій машині.',
    )
  })

  test('the last read error is added to the answer of on and show', () => {
    expect(replyText({ kind: 'show' }, { kind: 'no-data' }, 'usage: boom')).toBe(
      'Датчик увімкнено на цій машині. Даних ще немає: вони з’являться після першої відповіді Claude. Остання помилка читання: usage: boom',
    )
  })
})

describe('the stored values', () => {
  test('a turn mark is stored under the session id', () => {
    expect(turnKey('abc-123')).toBe('turn:abc-123')
  })

  test('a mark is a time; anything else reads as no mark', () => {
    expect(readTurnMark(1_234_567)).toBe(1_234_567)
    expect(readTurnMark(0)).toBe(0)
    expect(readTurnMark(-5)).toBeUndefined()
    expect(readTurnMark(Number.NaN)).toBeUndefined()
    expect(readTurnMark('12')).toBeUndefined()
    expect(readTurnMark(null)).toBeUndefined()
    expect(readTurnMark(undefined)).toBeUndefined()
  })

  test('a mark is pruned when it is invalid or a week old', () => {
    const now = 100 * DAY
    expect(isStaleMark(now - 6 * DAY, now)).toBe(false)
    expect(isStaleMark(now - 8 * DAY, now)).toBe(true)
    expect(isStaleMark('x', now)).toBe(true)
    expect(isStaleMark(undefined, now)).toBe(true)
  })

  test('the cache lifetime option is a whole number of minutes from 1 to 60, 60 when unusable', () => {
    expect(configuredCacheMinutes(60)).toBe(60)
    expect(configuredCacheMinutes(5)).toBe(5)
    expect(configuredCacheMinutes('5')).toBe(5)
    expect(configuredCacheMinutes(5.4)).toBe(5)
    expect(configuredCacheMinutes(0)).toBe(1)
    expect(configuredCacheMinutes(-3)).toBe(1)
    expect(configuredCacheMinutes(500)).toBe(60)
    expect(configuredCacheMinutes('soon')).toBe(60)
    expect(configuredCacheMinutes(undefined)).toBe(60)
    expect(configuredCacheMinutes(Number.NaN)).toBe(60)
  })
})
