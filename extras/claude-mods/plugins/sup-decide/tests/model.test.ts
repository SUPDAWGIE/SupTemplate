// The pure half of the mod: which answers end with numbered proposals, what the card shows for
// each, and the exact words each button sends. Expected texts are written out here, not computed
// by the functions under test.
import { describe, expect, test } from 'claude-code/testing'

import {
  LABEL_MAX,
  MAX_ITEMS,
  SIMPLER_TEXT,
  actionOf,
  findProposals,
  pickKey,
  pickedText,
  viewFor,
} from '../hooks/model'
import { NOT_PROPOSALS, PROPOSALS } from './fixtures'

const labels = (text: string) => findProposals(text)?.map(item => item.label) ?? null

describe('an answer that ends with numbered proposals', () => {
  for (const fixture of PROPOSALS) {
    test(fixture.name, () => {
      expect(labels(fixture.text)).toEqual(fixture.items)
    })
  }

  test('items keep the numbers the answer gave them', () => {
    const found = findProposals(PROPOSALS[0]?.text ?? '')
    expect(found?.map(item => item.n)).toEqual([1, 2, 3])
  })

  test('a long item is clipped for the card, with an ellipsis', () => {
    const long = 'Переписати '.repeat(30).trim()
    const found = findProposals(['Пропоную:', `1. ${long}`, '2. Коротко.'].join('\n'))
    const label = found?.[0]?.label ?? ''
    expect(label.length).toBeLessThanOrEqual(LABEL_MAX)
    expect(label.length).toBeGreaterThan(LABEL_MAX - 12)
    expect(label).toEndWith('…')
    expect(found?.[1]?.label).toBe('Коротко.')
  })

  test(`at most ${MAX_ITEMS} items make a card`, () => {
    const list = (count: number) =>
      ['Пропоную:', ...Array.from({ length: count }, (_, i) => `${i + 1}. Крок ${i + 1}.`)].join('\n')
    expect(findProposals(list(MAX_ITEMS))).toHaveLength(MAX_ITEMS)
    expect(findProposals(list(MAX_ITEMS + 1))).toBeNull()
  })
})

describe('an answer whose list is no set of proposals, or not where it ends', () => {
  for (const fixture of NOT_PROPOSALS) {
    test(fixture.name, () => {
      expect(labels(fixture.text)).toBeNull()
    })
  }

  test('an answer with no list, or no text', () => {
    expect(findProposals('Готово, усе працює.')).toBeNull()
    expect(findProposals('')).toBeNull()
  })
})

describe('the words a press sends', () => {
  const items = [
    { n: 1, label: 'Додати тест' },
    { n: 2, label: 'Оновити README' },
    { n: 3, label: 'Переписати розбір' },
  ]

  test('Простіше asks to restate the last answer more simply and shorter, in Ukrainian', () => {
    expect(SIMPLER_TEXT).toBe('Перекажи свою останню відповідь простіше й коротше.')
  })

  test('Надіслати sends one line, in the order of the items', () => {
    expect(pickedText(items, { '3': 'separate', '1': 'yes', '2': 'no' })).toBe('1 — так, 2 — ні, 3 — окрема сесія')
  })

  test('items left unpicked are left out', () => {
    expect(pickedText(items, { '3': 'no', '1': 'yes' })).toBe('1 — так, 3 — ні')
    expect(pickedText(items, {})).toBe('')
  })

  test('a pick for a number the card does not hold is ignored', () => {
    expect(pickedText(items, { '7': 'yes', '2': 'yes' })).toBe('2 — так')
  })
})

describe('button keys', () => {
  test('each key names one action', () => {
    expect(actionOf('simpler')).toEqual({ kind: 'simpler' })
    expect(actionOf('send')).toEqual({ kind: 'send' })
    expect(actionOf(pickKey(2, 'yes'))).toEqual({ kind: 'pick', n: 2, choice: 'yes' })
    expect(actionOf(pickKey(9, 'separate'))).toEqual({ kind: 'pick', n: 9, choice: 'separate' })
  })

  test('a key of no action is none', () => {
    expect(actionOf('pick-2-maybe')).toBeNull()
    expect(actionOf('pick-x-yes')).toBeNull()
    expect(actionOf('refresh')).toBeNull()
  })
})

describe('the view of an answer', () => {
  test('an empty answer gives no view', () => {
    expect(viewFor('t1', '')).toBeNull()
    expect(viewFor('t1', '  \n ')).toBeNull()
  })

  test('an answer without proposals gives a view with no items', () => {
    expect(viewFor('t1', 'Готово.')).toEqual({ key: 't1', items: null, picks: {}, sent: null })
  })

  test('an answer with proposals gives its items and no picks yet', () => {
    const view = viewFor('t2', PROPOSALS[1]?.text ?? '')
    expect(view?.key).toBe('t2')
    expect(view?.items?.map(item => item.n)).toEqual([1, 2])
    expect(view?.picks).toEqual({})
    expect(view?.sent).toBeNull()
  })
})
