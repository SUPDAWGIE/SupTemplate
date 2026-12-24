// sup-decide: one-tap answers on the band above the prompt. After Claude's latest answer the band
// shows Простіше, which sends a request to restate that answer more simply and shorter. When the
// answer ends with numbered proposals, a card above it gives each item Так / Ні / Окрема сесія,
// and Надіслати sends the picks as one line. Each send is the owner's press and goes as the
// owner's own words; nothing here answers, approves or dismisses anything by itself, and the mod
// keeps no timer. It draws on the terminal and the desktop app only, never while Claude works.
// The engine follows `$` through the module, so every function that takes it is declared at the
// top level.
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { DecideView } from '../types'
import {
  CARD_TITLE,
  CHOICES,
  CHOICE_LABELS,
  CHOSEN_MARK,
  NOTHING_PICKED,
  NOTHING_TO_SEND,
  NOT_SENT,
  PRESS_FAILED,
  SEND_LABEL,
  SENT_PREFIX,
  SIMPLER_LABEL,
  SIMPLER_TEXT,
  actionOf,
  pickKey,
  pickedText,
  togglePick,
  viewFor,
} from './model'
import type { Action } from './model'

type Engine = EngineInterface

const PLUGIN = 'sup-decide'
/** The key of an answer read back from the transcript when the session started. */
const RESTORED = 'restored'
/** Below this width a card row puts its three buttons under the label. */
const NARROW_COLUMNS = 64
const SIMPLER: Action = { kind: 'simpler' }
const SEND: Action = { kind: 'send' }

const answer = atom({ plugin: 'sup-decide', key: 'answer' } as const, null)

const shortError = (err: unknown): string =>
  String((err as { message?: unknown } | undefined)?.message ?? err)
    .replace(/\s+/g, ' ')
    .slice(0, 160)

// ── the answer the band is about ────────────────────────────────────────────

/** A finished main-thread turn: its answer becomes the band's, with no picks; null clears the band. */
async function takeAnswer($: Engine, key: string, text: string | null): Promise<void> {
  const view = text === null ? null : viewFor(key, text)
  await update($, answer, () => view)
}

/** At the session's start, or a reload, with no answer held: the one the transcript ends with. */
async function restore($: Engine): Promise<void> {
  try {
    if ((await read($, answer)) !== null) return
    const rows = await $.session.messages()
    if (!Array.isArray(rows)) return
    const last = rows.at(-1)
    if (last === undefined || last.role !== 'assistant' || last.toolUses.length > 0) return
    const view = viewFor(RESTORED, last.text)
    if (view !== null) await update($, answer, current => current ?? view)
  } catch {
    // the band waits for the next answer
  }
}

async function clearAnswer($: Engine): Promise<void> {
  await update($, answer, () => null)
}

// ── presses ─────────────────────────────────────────────────────────────────

/** One press of a band Button. Never throws: a failure is a short toast. */
async function perform($: Engine, action: Action): Promise<void> {
  try {
    if (action.kind === 'pick') {
      const { n, choice } = action
      await update($, answer, v => (v === null ? v : togglePick(v, n, choice)))
    } else if (action.kind === 'simpler') {
      await sendSimpler($)
    } else {
      await sendPicks($)
    }
  } catch (err) {
    $.ui.toast(`${PRESS_FAILED}: ${shortError(err)}`)
  }
}

/** Простіше: marks the answer sent, so a second press sends nothing, then sends the request. */
async function sendSimpler($: Engine): Promise<void> {
  const claim = { key: '' }
  await update($, answer, v => {
    claim.key = ''
    if (v === null || v.sent !== null) return v
    claim.key = v.key
    return { ...v, sent: SIMPLER_TEXT }
  })
  if (claim.key !== '') void submit($, claim.key, SIMPLER_TEXT)
}

/** Надіслати: the picks as one line, sent once; with nothing picked, a toast and nothing sent. */
async function sendPicks($: Engine): Promise<void> {
  const claim = { key: '', text: '', isEmpty: false }
  await update($, answer, v => {
    claim.key = ''
    claim.isEmpty = false
    if (v === null || v.sent !== null || v.items === null) return v
    const line = pickedText(v.items, v.picks)
    if (line === '') {
      claim.isEmpty = true
      return v
    }
    claim.key = v.key
    claim.text = line
    return { ...v, sent: line }
  })
  if (claim.isEmpty) $.ui.toast(NOTHING_TO_SEND)
  if (claim.key !== '') void submit($, claim.key, claim.text)
}

/**
 * Sends the line as the owner's own words. A refusal gives this answer its buttons back, picks
 * kept, and says why in a toast. Not awaited by the press: the prompt waits for the session to
 * go idle, and a press should not.
 */
async function submit($: Engine, key: string, text: string): Promise<void> {
  let failure: string | null = null
  try {
    const result = await $.prompt.submit({ text, asUser: true })
    if (typeof result.drop === 'string') failure = result.drop
  } catch (err) {
    failure = shortError(err)
  }
  if (failure === null) return
  await update($, answer, v => (v !== null && v.key === key && v.sent === text ? { ...v, sent: null } : v)).catch(
    () => undefined,
  )
  $.ui.toast(`${NOT_SENT}: ${failure}`)
}

// ── hooks ───────────────────────────────────────────────────────────────────

export const register: Register = on => {
  // A session that starts (or reloads the mod) on a finished answer shows the band for it.
  on('session.start', async ($, e, next) => {
    void restore($)
    return next(e)
  })

  // /clear, /resume or the end: the answer on screen is no longer this one.
  on('session.end', async ($, e, next) => {
    await clearAnswer($).catch(() => undefined)
    return next(e)
  })

  // The main loop's answer is the band's; an interrupted or failed turn clears it. A subagent's
  // turn is not the owner's answer.
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      const text = e.reason === 'answer' ? e.answer : null
      await takeAnswer($, e.turnId, text).catch(() => undefined)
    }
    return next(e)
  })

  // Presses are handled by the Button's key, not by the closure it was drawn with: another mod's
  // band redraw between the click and its dispatch would leave that closure's handle behind.
  on('ui.press', { plugin: PLUGIN }, async ($, e, next) => {
    const action = actionOf(e.element)
    if (e.component !== 'AbovePrompt' || action === null) return next(e)
    await perform($, action)
    return { element: e.element }
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const below = await next(e)
    const v: DecideView | null = await read($, answer)
    // The terminal and the desktop app only: on the phone and in VS Code nothing changes.
    if (e.surface !== 'terminal' && e.surface !== 'desktop') return below
    if (v === null || e.props.hasSurvey || e.props.isWorking || e.props.view?.agentId !== undefined) return below
    const { Box, Text, Button } = $.ui.resolve(e)

    if (v.sent !== null) {
      return (
        <Box flexDirection="column">
          <Box key="decide-sent">
            <Text dimColor wrap="truncate-end">{`${SENT_PREFIX}«${v.sent}»`}</Text>
          </Box>
          {below}
        </Box>
      )
    }

    const items = v.items
    const picked = items === null ? '' : pickedText(items, v.picks)
    // A width of 0 is one the surface has not measured: drawn wide.
    const isNarrow = e.props.bodyColumns > 0 && e.props.bodyColumns < NARROW_COLUMNS
    return (
      <Box flexDirection="column">
        {items === null ? null : (
          <Box key="decide-card" flexDirection="column">
            <Text dimColor>{CARD_TITLE}</Text>
            {items.map(item => (
              <Box key={`item-${item.n}`} flexDirection={isNarrow ? 'column' : 'row'} gap={isNarrow ? 0 : 1}>
                <Box flexGrow={1} flexShrink={1} minWidth={0}>
                  <Text wrap="truncate-end">{`${item.n}. ${item.label}`}</Text>
                </Box>
                <Box flexDirection="row" gap={1} flexShrink={0}>
                  {CHOICES.map(choice => {
                    const isChosen = v.picks[String(item.n)] === choice
                    const action: Action = { kind: 'pick', n: item.n, choice }
                    return (
                      <Button
                        key={pickKey(item.n, choice)}
                        label={isChosen ? `${CHOSEN_MARK}${CHOICE_LABELS[choice]}` : CHOICE_LABELS[choice]}
                        {...(isChosen ? { variant: 'primary' as const } : {})}
                        onPress={() => void perform($, action)}
                      />
                    )
                  })}
                </Box>
              </Box>
            ))}
          </Box>
        )}
        <Box key="decide-row" flexDirection="row" gap={1}>
          {items === null ? null : (
            <Button
              key="send"
              label={SEND_LABEL}
              {...(picked === '' ? { dimColor: true } : { variant: 'primary' as const })}
              onPress={() => void perform($, SEND)}
            />
          )}
          {items === null ? null : (
            <Box key="decide-preview" flexGrow={1} flexShrink={1} minWidth={0}>
              <Text dimColor={picked === ''} wrap="truncate-end">
                {picked === '' ? NOTHING_PICKED : picked}
              </Text>
            </Box>
          )}
          <Button key="simpler" label={SIMPLER_LABEL} onPress={() => void perform($, SIMPLER)} />
        </Box>
        {below}
      </Box>
    )
  }).catch(($, e, next) => next(e))
}
