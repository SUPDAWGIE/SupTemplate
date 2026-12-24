// The sup-decide state contract: what the band above the prompt draws from. hooks/model.ts builds
// it from Claude's latest answer; hooks/register.tsx keeps it in $.state and changes it only on
// the owner's presses, a finished turn, the session's start and its end. Nothing is written to
// $.store or to disk, so the answer's text never leaves the session.

/** What the owner picked for one proposal: Так, Ні or Окрема сесія. */
export type DecideChoice = 'yes' | 'no' | 'separate'

/** One proposal of the numbered list the answer ends with. */
export type DecideItem = {
  /** Its number in the answer (1, 2, ...), the one the sent line names. */
  n: number
  /** Its first line, markdown stripped and clipped: what the card shows. */
  label: string
}

/** Claude's latest main-thread answer, as far as the band needs it. */
export type DecideView = {
  /** Which answer: the id of the turn that ended with it, or `restored` when read back at the start. */
  key: string
  /** The proposals it ends with; null when it does not end with a numbered list of proposals. */
  items: DecideItem[] | null
  /** The owner's picks so far, by item number ("1", "2", ...). */
  picks: Record<string, DecideChoice>
  /** The line sent for this answer (Простіше or Надіслати); null until a press sent one. */
  sent: string | null
}

declare module 'claude-code' {
  interface PluginState {
    'sup-decide': {
      /** The latest answer and the owner's picks for it; null before the first answer, after an interrupted turn and after /clear. */
      answer: DecideView | null
    }
  }
}
