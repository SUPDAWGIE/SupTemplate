// The mod as the owner meets it, through the engine: the band above the prompt after Claude's
// latest answer, the Простіше button, the checklist card and its Надіслати button, on the
// terminal and the desktop surfaces. The test's hooks stand for the engine: the turn's end, the
// transcript, the prompt queue and the toasts. Above all: nothing is ever sent without a press.
import type { On, SessionMessage } from 'claude-code'
import type { Engine, MockClock } from 'claude-code/testing'
import { describe, expect, mock, test } from 'claude-code/testing'

import { NOT_PROPOSALS, PROPOSALS } from './fixtures'

const PLUGIN = 'sup-decide'
const ROOT = 'D:/fixture/project'
const NOW = 1_000_000
const DAY = 24 * 60 * 60 * 1000
const SURFACES = ['terminal', 'desktop'] as const
const SIMPLER = 'Перекажи свою останню відповідь простіше й коротше.'
const NEXT_STEPS = PROPOSALS[0]?.text ?? ''
const ENGLISH_STEPS = PROPOSALS[2]?.text ?? ''
const REPORT = NOT_PROPOSALS[0]?.text ?? ''

type Submit = { text: string; asUser: boolean; plugin: string | undefined }

type World = {
  submits: Submit[]
  toasts: string[]
  messages: SessionMessage[]
  /** When set, the prompt queue refuses submissions with this reason. */
  drop: string | undefined
  /** What reached the engine's own drawing beneath the plugin. */
  rendered: { component: string; props: unknown }[]
  /** AskUserQuestion calls that reached the engine beneath the plugin. */
  dialogCalls: unknown[]
  clock: MockClock
}

function world(on: On): World {
  const w: World = {
    submits: [],
    toasts: [],
    messages: [],
    drop: undefined,
    rendered: [],
    dialogCalls: [],
    clock: mock.clock(on, { now: NOW }),
  }
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  on('session.end', ($, e) => ({ sessionId: e.sessionId }))
  on('turn.complete', ($, e) => ({ text: e.answer }))
  on('session.messages', () => ({ value: w.messages }))
  on('prompt.submit', ($, e) => {
    if (w.drop !== undefined) return { drop: w.drop }
    const origin = e.origin as { kind: string; name?: string; asUser?: boolean }
    w.submits.push({
      text: e.text,
      asUser: origin.asUser === true,
      plugin: origin.kind === 'plugin' ? origin.name : undefined,
    })
    return { text: e.text }
  })
  on('ui.toast', ($, e) => {
    w.toasts.push(e.text)
    return { value: undefined }
  })
  on('tool.call', { tool: 'AskUserQuestion' }, ($, e) => {
    w.dialogCalls.push(JSON.parse(JSON.stringify(e)))
    return { deny: 'the test answers no question' } as any
  })
  on('ui.render', ($, e) => {
    w.rendered.push({ component: e.component, props: JSON.parse(JSON.stringify(e.props)) })
    // The question dialog is core's own drawing: its tree holds exactly one engine node.
    if (e.component === 'AskUserQuestion') return { type: 'engine', ref: 0 } as const
    return $.ui.resolve(e).Box({})
  })
  return w
}

const start = ($: Engine) => $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })

async function answered($: Engine, w: World, text: string, turnId: string, agentId?: string): Promise<void> {
  const base = { answer: text, durationMs: 1000, isAborted: false, turnId, reason: 'answer' as const }
  await $.turn.complete(agentId === undefined ? base : { ...base, agentId })
  await w.clock.settle()
}

type BandProps = { hasSurvey?: boolean; isWorking?: boolean; bodyColumns?: number; agentId?: string }

const bandProps = (over: BandProps = {}) => ({
  hasSurvey: over.hasSurvey ?? false,
  isCollapsed: false,
  isWorking: over.isWorking ?? false,
  maxRows: 14,
  bodyColumns: over.bodyColumns ?? 100,
  scroll: { offset: 0, bodyRows: 14 },
  view: over.agentId === undefined ? {} : { agentId: over.agentId },
})

const band = ($: Engine, surface: 'terminal' | 'desktop' | 'mobile' | 'vscode', over: BandProps = {}) =>
  $.ui.mount({ plugin: PLUGIN, surface, component: 'AbovePrompt', props: bandProps(over) })

type Drawing = Awaited<ReturnType<typeof band>>

const text = async (ui: Drawing, key: string): Promise<string | undefined> => (await ui.find({ key }))?.text
const buttons = async (ui: Drawing): Promise<number> => (await ui.findAll({ type: 'Button' })).length

async function press(ui: Drawing, w: World, key: string): Promise<void> {
  await ui.press({ key })
  await w.clock.settle()
}

describe('Простіше under the latest answer', () => {
  test('no answer yet: the band draws nothing of its own', async ($, on) => {
    world(on)
    await start($)
    for (const surface of SURFACES) {
      const ui = await band($, surface)
      expect(await buttons(ui)).toBe(0)
      await ui.unmount()
    }
  })

  test('after an answer, Простіше sends the restate request as the owner, once', async ($, on) => {
    const w = world(on)
    await start($)
    for (const surface of SURFACES) {
      w.submits.length = 0
      await answered($, w, REPORT, `turn-${surface}`)
      const ui = await band($, surface)
      expect((await ui.find({ key: 'simpler' }))?.text).toBe('Простіше')
      expect(w.submits).toEqual([])
      await press(ui, w, 'simpler')
      expect(w.submits).toEqual([{ text: SIMPLER, asUser: true, plugin: PLUGIN }])
      expect(await ui.find({ key: 'simpler' })).toBeUndefined()
      expect(await text(ui, 'decide-sent')).toContain(SIMPLER)
      await ui.unmount()
    }
  })

  test('two presses at once send one request', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, REPORT, 'turn-1')
    const ui = await band($, 'desktop')
    await Promise.allSettled([ui.press({ key: 'simpler' }), ui.press({ key: 'simpler' })])
    await w.clock.settle()
    expect(w.submits).toHaveLength(1)
  })
})

describe('the checklist card', () => {
  test('an answer ending with proposals gets a row per item with Так, Ні, Окрема сесія', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    for (const surface of SURFACES) {
      const ui = await band($, surface)
      expect(await text(ui, 'item-1')).toContain('1. Додати тест на дуже довгу відповідь')
      expect(await text(ui, 'item-3')).toContain('3. Переписати README простішими словами.')
      for (const n of [1, 2, 3]) {
        expect((await ui.find({ key: `pick-${n}-yes` }))?.text).toBe('Так')
        expect((await ui.find({ key: `pick-${n}-no` }))?.text).toBe('Ні')
        expect((await ui.find({ key: `pick-${n}-separate` }))?.text).toBe('Окрема сесія')
      }
      expect((await ui.find({ key: 'send' }))?.text).toBe('Надіслати')
      expect((await ui.find({ key: 'simpler' }))?.text).toBe('Простіше')
      expect(await text(ui, 'decide-preview')).toBe('нічого не вибрано')
      await ui.unmount()
    }
    expect(w.submits).toEqual([])
  })

  test('the picks show on the card, and Надіслати sends them as one line', async ($, on) => {
    const w = world(on)
    await start($)
    for (const surface of SURFACES) {
      w.submits.length = 0
      await answered($, w, NEXT_STEPS, `turn-${surface}`)
      const ui = await band($, surface)
      await press(ui, w, 'pick-1-yes')
      await press(ui, w, 'pick-2-no')
      await press(ui, w, 'pick-3-separate')
      expect(w.submits).toEqual([])
      expect(await text(ui, 'decide-preview')).toBe('1 — так, 2 — ні, 3 — окрема сесія')
      const chosen = await ui.find({ key: 'pick-1-yes' })
      expect(chosen?.text).toBe('✓ Так')
      expect(chosen?.props.variant).toBe('primary')
      expect((await ui.find({ key: 'pick-1-no' }))?.props.variant).toBeUndefined()
      await press(ui, w, 'send')
      expect(w.submits).toEqual([{ text: '1 — так, 2 — ні, 3 — окрема сесія', asUser: true, plugin: PLUGIN }])
      expect(await ui.find({ key: 'send' })).toBeUndefined()
      expect(await text(ui, 'decide-sent')).toContain('1 — так, 2 — ні, 3 — окрема сесія')
      await ui.unmount()
    }
  })

  test('a second press of a pick clears it; another choice replaces it; unpicked items are left out', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'terminal')
    await press(ui, w, 'pick-1-yes')
    await press(ui, w, 'pick-1-yes')
    expect(await text(ui, 'decide-preview')).toBe('нічого не вибрано')
    await press(ui, w, 'pick-1-yes')
    await press(ui, w, 'pick-3-separate')
    await press(ui, w, 'pick-3-no')
    expect(await text(ui, 'decide-preview')).toBe('1 — так, 3 — ні')
    await press(ui, w, 'send')
    expect(w.submits.map(s => s.text)).toEqual(['1 — так, 3 — ні'])
  })

  test('Надіслати with nothing picked sends nothing and says why', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'desktop')
    await press(ui, w, 'send')
    expect(w.submits).toEqual([])
    expect(w.toasts.join('\n')).toContain('Так')
    expect((await ui.find({ key: 'send' }))?.text).toBe('Надіслати')
  })

  test('an answer without proposals gets Простіше alone', async ($, on) => {
    const w = world(on)
    await start($)
    for (const [i, fixture] of NOT_PROPOSALS.entries()) {
      await answered($, w, fixture.text, `turn-${i}`)
      const ui = await band($, 'terminal')
      expect(await ui.find({ key: 'send' })).toBeUndefined()
      expect(await ui.find({ key: 'pick-1-yes' })).toBeUndefined()
      expect((await ui.find({ key: 'simpler' }))?.text).toBe('Простіше')
      await ui.unmount()
    }
  })

  test('a new answer starts with no picks', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'terminal')
    await press(ui, w, 'pick-2-yes')
    await answered($, w, ENGLISH_STEPS, 'turn-2')
    expect(await text(ui, 'decide-preview')).toBe('нічого не вибрано')
    expect(await text(ui, 'item-1')).toContain('Wire the card into the pane as well.')
    expect(await ui.find({ key: 'item-3' })).toBeUndefined()
  })

  test('a narrow band keeps every button, the label above them', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'terminal', { bodyColumns: 40 })
    expect(await buttons(ui)).toBe(3 * 3 + 2)
    expect((await ui.find({ key: 'item-2' }))?.props.flexDirection).toBe('column')
  })

  test('a refused send says why and gives the buttons back, picks kept', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'terminal')
    await press(ui, w, 'pick-1-yes')
    w.drop = 'a hook held the prompt'
    await press(ui, w, 'send')
    expect(w.submits).toEqual([])
    expect(w.toasts.join('\n')).toContain('a hook held the prompt')
    expect((await ui.find({ key: 'send' }))?.text).toBe('Надіслати')
    expect(await text(ui, 'decide-preview')).toBe('1 — так')
    w.drop = undefined
    await press(ui, w, 'send')
    expect(w.submits.map(s => s.text)).toEqual(['1 — так'])
  })
})

describe('nothing is sent without a press', () => {
  test('answers, drawings, redraws, a day on the clock and the session end send nothing', async ($, on) => {
    const w = world(on)
    await start($)
    for (const [i, fixture] of [...PROPOSALS, ...NOT_PROPOSALS].entries()) {
      await answered($, w, fixture.text, `turn-${i}`)
    }
    await answered($, w, NEXT_STEPS, 'turn-last')
    for (const surface of SURFACES) {
      const ui = await band($, surface)
      await ui.redraw(bandProps({ isWorking: true }))
      await ui.redraw(bandProps())
      await w.clock.advance(DAY)
      await ui.unmount()
    }
    await $.session.end({ reason: 'clear', sessionId: 's-1', resume: { id: 's-1' } })
    await w.clock.advance(DAY)
    expect(w.submits).toEqual([])
    expect(w.toasts).toEqual([])
  })

  test('the question dialog is left to the engine: drawn as asked, never answered', async ($, on) => {
    const w = world(on)
    await start($)
    const questions = [
      {
        question: 'Як назвати кнопку?',
        header: 'Кнопка',
        multiSelect: false,
        options: [
          { label: 'Ясніше', description: 'Коротке слово.' },
          { label: 'Простіше (Recommended)', description: 'Як просив власник.' },
        ],
      },
    ]
    for (const surface of SURFACES) {
      const ui = await $.ui.mount({
        plugin: PLUGIN,
        surface,
        component: 'AskUserQuestion',
        props: { tool: 'AskUserQuestion', questions },
      })
      expect(await ui.findAll({ type: 'Button' })).toHaveLength(0)
      await ui.unmount()
    }
    const drawn = w.rendered.filter(r => r.component === 'AskUserQuestion')
    expect(drawn).toHaveLength(2)
    for (const r of drawn) expect(r.props).toEqual({ tool: 'AskUserQuestion', questions })
    await $.tool.call({ tool: 'AskUserQuestion', questions } as any)
    await w.clock.advance(DAY)
    expect(w.dialogCalls).toHaveLength(1)
    expect((w.dialogCalls[0] as { questions?: unknown }).questions).toEqual(questions)
    expect(w.submits).toEqual([])
  })
})

describe('when the band stays empty', () => {
  test('while Claude works, while a survey holds the band, while a subagent transcript is open', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    for (const surface of SURFACES) {
      for (const over of [{ isWorking: true }, { hasSurvey: true }, { agentId: 'agent-7' }]) {
        const ui = await band($, surface, over)
        expect(await buttons(ui)).toBe(0)
        await ui.unmount()
      }
    }
  })

  test('on the phone and in VS Code nothing changes', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    for (const surface of ['mobile', 'vscode'] as const) {
      const ui = await band($, surface)
      expect(await buttons(ui)).toBe(0)
      await ui.unmount()
    }
  })

  test('an interrupted turn leaves no band; a subagent turn does not replace the answer', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    await answered($, w, 'Subagent report: all files read.', 'turn-sub', 'agent-3')
    const ui = await band($, 'terminal')
    expect(await text(ui, 'item-1')).toContain('Додати тест')
    await $.turn.complete({ answer: 'Почав писати', durationMs: 500, isAborted: true, turnId: 'turn-2', reason: 'aborted' })
    await w.clock.settle()
    expect(await buttons(ui)).toBe(0)
  })

  test('/clear empties the band', async ($, on) => {
    const w = world(on)
    await start($)
    await answered($, w, NEXT_STEPS, 'turn-1')
    const ui = await band($, 'desktop')
    expect(await buttons(ui)).toBeGreaterThan(0)
    await $.session.end({ reason: 'clear', sessionId: 's-1', resume: { id: 's-1' } })
    await w.clock.settle()
    expect(await buttons(ui)).toBe(0)
  })
})

describe('a session that starts on a finished answer', () => {
  test('the band picks up the answer the transcript ends with', async ($, on) => {
    const w = world(on)
    w.messages = [
      { role: 'user', text: 'Що далі?', toolUses: [] },
      { role: 'assistant', text: NEXT_STEPS, toolUses: [] },
    ]
    await start($)
    await w.clock.settle()
    const ui = await band($, 'terminal')
    expect(await text(ui, 'item-2')).toContain('Прибрати старий скрипт')
    expect(w.submits).toEqual([])
  })

  test('a transcript that ends with the owner’s prompt draws nothing', async ($, on) => {
    const w = world(on)
    w.messages = [
      { role: 'assistant', text: NEXT_STEPS, toolUses: [] },
      { role: 'user', text: '1 — так', toolUses: [] },
    ]
    await start($)
    await w.clock.settle()
    const ui = await band($, 'terminal')
    expect(await buttons(ui)).toBe(0)
  })
})
