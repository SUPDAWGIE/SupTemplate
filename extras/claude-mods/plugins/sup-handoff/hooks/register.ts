// sup-handoff: when the context fills past a threshold, asks whether to hand the work on. On
// "Передати" (or /sup-handoff-now) it runs /sup-handoff with a marker path and waits for the handoff
// turn to write the handoff's path into that marker. The target (/sup-handoff-target) decides what
// follows. session, the default: the handoff turn itself starts a new desktop-app session and names
// it on the marker's second line; the mod reports that and leaves this session as it is, for
// reading. clear, or a session handoff whose new session did not start: the mod deletes the marker,
// runs /clear and submits the resume line. While a handoff of this conversation is under way it
// refuses the commands that switch conversations, so its /clear can only end the handed-off session.
// Decisions live in flow.ts; this file wires them to the engine. The engine follows `$` through the
// module, so every function that takes it is declared at the top level.
import type { Hook, Register, Timer } from 'claude-code'

import {
  AUTO_COMMAND,
  AUTO_MODE_PATH,
  AUTO_USAGE,
  CLEARING_NOW_TEXT,
  COUNTDOWN_MS,
  DEFAULT_ASK_AT,
  RUN_REGISTRY_PATH,
  FAILURE_TOAST_MS,
  HAND_OFF,
  MARKER_DIR,
  NOTE_JOINING_TEXT,
  NOTE_LATE_FOR_SESSION_TEXT,
  NOT_NOW,
  TARGET_COMMAND,
  TARGET_PATH,
  TARGET_USAGE,
  QUESTION_HEADER,
  START_WAIT_MS,
  WAIT_MS,
  askAtAfterNotNow,
  autoCommandText,
  autoModeFile,
  buildMark,
  continuedText,
  fallbackText,
  isHandoffTarget,
  isSessionMarker,
  noteFileFor,
  cancelFileFor,
  unclearText,
  cancelledStartedText,
  cancelledStayText,
  CANCELLED_SESSION_TEXT,
  CANCELLED_STILL_RUNNING_TEXT,
  parseNewSession,
  parseTarget,
  targetCommandText,
  targetFile,
  cancelText,
  cancelledByOwnerText,
  configuredAskAt,
  countdownCancelledText,
  countdownText,
  decideMeasure,
  expiredText,
  failureAfterClear,
  failureBeforeClear,
  hasLiveRun,
  isAutoMode,
  judgeMarker,
  lateness,
  markerPathFor,
  noteTooLateText,
  ownClearText,
  parseAutoMode,
  parseMarkerText,
  questionText,
  readMark,
  resumeText,
  shouldAutoHandOff,
  skillRequestText,
  startedText,
  switchRefusedText,
  switchedText,
  waitDeadline,
  wrongClearText,
} from './flow'
import type { AutoMode, HandoffTarget, MarkerFacts, Pending } from './flow'

type Dollar = Parameters<Hook<'session.start'>>[0]

const PLUGIN = 'sup-handoff'
const SKILL = 'sup-handoff'
const KEY_PREFIX = 's:'
const MARK_TTL_MS = 30 * 24 * 60 * 60_000
// After a restart or a switch back, give the session a moment before resuming a pending handoff.
const RESUME_DELAY_MS = 2_000
const PROCESS_TIMEOUT_MS = 15_000
const NEW_SESSION_POLLS = 50
const NEW_SESSION_POLL_MS = 100

// Module variables start over on a reload or in a new process; $.store keeps what must survive
// (the desktop app puts an idle session to sleep and wakes it in a new process).
let base = DEFAULT_ASK_AT
let sid = ''
let askAt = DEFAULT_ASK_AT
let isArmed = true
let pending: Pending | null = null
let isAsking = false
let isStarting = false
// A /clear or a resume moved the process to another session id: its first figures are stale.
let isNextSessionDisarmed = false
// A main-loop turn is running: the question waits for its end.
let isTurnRunning = false
let isAskDeferred = false
// Background work (subagents, shells, monitors) in flight at the last main-turn end, as the classic
// Stop hook lists it. A handoff then would leave that work's result to a context that never asked
// for it, so the question waits until none is left; /sup-handoff-now is the owner's own choice.
let isBackgroundBusy = false
// The ids this conversation had before each /clear: an AutoPilot run keeps the id it started under,
// so after a handoff the run is still this conversation's. Lost on a restart, which then asks.
let earlierIds: string[] = []
let lastPercent: number | undefined
// The session the last /clear ended, as session.end reports it.
let clearedFrom: string | null = null
let waitTimer: Timer | null = null
// The automatic handoff's countdown, started where the question would be asked (auto-mode.json
// says always, or autopilot while this session owns a live AutoPilot run). Module state only: a
// reload or a restart drops it, and the next safe point starts it again.
type Countdown = { percent: number; forSession: string; timer: Timer | null }
let countdown: Countdown | null = null
// The countdown ran out during a turn or background work: the handoff waits, as the question does,
// for the next safe turn end (isAskDeferred), and a cancel meanwhile still counts as Не зараз.
let heldAutoPercent: number | null = null
let queue: Promise<void> = Promise.resolve()

// One state change at a time. Hooks never await this queue: an item may wait for the session to go
// idle (/clear, the resume line), and a hook waiting on it would keep the session busy.
const serial = (work: () => Promise<void>): Promise<void> => {
  queue = queue.then(work).catch(() => undefined)
  return queue
}

const shortError = (err: unknown): string =>
  String((err as { message?: unknown } | undefined)?.message ?? err)
    .replace(/\s+/g, ' ')
    .slice(0, 160)

const joinPath = (root: string, rel: string): string => `${root.replace(/[\\/]+$/, '')}/${rel}`

// A handoff of the open conversation is under way (module state only: usable where `$` is not). A
// cancelled one only waits to read its marker; it never clears, so it guards nothing.
const isHandoffHere = (): boolean => pending !== null && pending.cancelled !== true

// A failure is kept in the transcript and shown as a long toast.
function report($: Dollar, text: string): void {
  $.ui.log(text)
  $.ui.toast(text, { timeoutMs: FAILURE_TOAST_MS })
}

// The store keeps a handoff across a restart; a failed write leaves the live flow going.
async function save($: Dollar): Promise<void> {
  if (!sid) return
  try {
    await $.store.set(KEY_PREFIX + sid, buildMark({ askAt, base, isArmed, pending, at: await $.clock.now() }))
  } catch (err) {
    $.ui.log(`sup-handoff: the store write failed (${shortError(err)})`, { to: 'debug' })
  }
}

// A /clear, /resume or /branch changes the session id with no session.start; follow it here. A
// pending handoff found under the new id is resumed or expired as after a restart.
async function syncSession($: Dollar): Promise<void> {
  const id = await $.session.id()
  if (id === sid) return
  waitTimer?.cancel()
  waitTimer = null
  stopCountdown()
  heldAutoPercent = null
  isAsking = false
  isAskDeferred = false
  const stored = readMark(await $.store.get(KEY_PREFIX + id).catch(() => undefined))
  sid = id
  if (stored) {
    askAt = stored.base === base ? stored.askAt : base
    isArmed = stored.isArmed
    pending = stored.pending
  } else {
    askAt = base
    isArmed = !isNextSessionDisarmed
    pending = null
  }
  isNextSessionDisarmed = false
  if (pending) await resumeLoaded($, pending)
}

async function resumeLoaded($: Dollar, p: Pending): Promise<void> {
  const now = await $.clock.now()
  if (p.phase === 'submitting') {
    $.clock.after(RESUME_DELAY_MS, () => void serial(() => submitResume($)))
    return
  }
  if (now >= waitDeadline(p)) {
    pending = null
    isArmed = true
    report($, expiredText(p))
    await save($)
    return
  }
  if (p.phase === 'writing') {
    armWait($, waitDeadline(p) - now + 1_000)
    $.clock.after(RESUME_DELAY_MS, () => void serial(() => check($, null)))
  } else {
    $.clock.after(RESUME_DELAY_MS, () => void serial(() => clearAndResume($)))
  }
}

async function prune($: Dollar): Promise<void> {
  const now = await $.clock.now()
  for (const key of await $.store.keys()) {
    if (!key.startsWith(KEY_PREFIX) || key === KEY_PREFIX + sid) continue
    const mark = readMark(await $.store.get(key))
    if (!mark || now - mark.at > MARK_TTL_MS) await $.store.delete(key)
  }
}

function armWait($: Dollar, ms: number): void {
  waitTimer?.cancel()
  waitTimer = $.clock.after(Math.max(0, ms), () => void serial(() => check($, null)))
}

async function cancel($: Dollar, text: string): Promise<void> {
  waitTimer?.cancel()
  waitTimer = null
  pending = null
  isArmed = true
  report($, text)
  await save($)
}

async function beginHandoff($: Dollar, note = ''): Promise<void> {
  await syncSession($)
  if (pending) return
  const target = await readTarget($)
  pending = {
    oldSessionId: sid,
    markerPath: markerPathFor(sid, target),
    startedAt: await $.clock.now(),
    writeTurnId: null,
    phase: 'writing',
    ...(note === '' ? {} : { note }),
  }
  isArmed = false
  await save($)
  // The skill's one argument is the marker path, so a session handoff's note reaches the new
  // session's prompt through a file beside the marker; a stale one from an earlier handoff goes.
  if (target === 'session') {
    await writeNote($, sid, note)
    await removeIfPresent($, joinPath(await $.session.root(), cancelFileFor(sid))).catch(() => undefined)
  }
  // The 15-minute wait starts with the handoff turn; until then the turn may queue behind another.
  armWait($, START_WAIT_MS + 1_000)
  $.clock.after(0, () => void runSkill($))
}

// /sup-handoff is a project skill, a slash command the person can type, so $.command.run runs it
// with the marker path as its one argument: one word, so the skill's `$1` is left alone and the
// engine appends it as ARGUMENTS. That is why the target rides in the marker's name
// (`<id>.session.path` or `<id>.path`) and a session handoff's note in a file, rather than in a
// second argument. The skill's "When the sup-handoff mod runs you" section says what to do with it.
// Where the skill is not a listed command, Claude is asked to run it (a plugin's $.prompt.submit
// refuses a text that begins with `/`).
async function runSkill($: Dollar): Promise<void> {
  const p = pending
  if (!p || p.phase !== 'writing') return
  const isListed = await $.command.list().then(
    list => list.some(command => command.name === SKILL),
    () => true,
  )
  let failure: string | undefined
  try {
    if (isListed) {
      await $.command.run({ command: SKILL, args: p.markerPath })
    } else {
      const result = await $.prompt.submit({ text: skillRequestText(p.markerPath), asUser: true })
      if (typeof result.drop === 'string') failure = `запит на /${SKILL} відхилено (${result.drop})`
    }
  } catch (err) {
    failure = `не вдалося запустити /${SKILL} (${shortError(err)})`
  }
  if (failure !== undefined) {
    const text = failureBeforeClear(failure, undefined, p.markerPath)
    await serial(() => cancelIfStill($, p.startedAt, text))
  }
}

async function cancelIfStill($: Dollar, startedAt: number, text: string): Promise<void> {
  if (pending?.phase === 'writing' && pending.startedAt === startedAt) await cancel($, text)
}

// The handoff turn started: its 15-minute wait for the marker starts now.
async function markWriteTurn($: Dollar, turnId: string): Promise<void> {
  const p = pending
  if (!p || p.phase !== 'writing' || p.writeTurnId !== turnId || p.writeStartedAt !== undefined) return
  pending = { ...p, writeStartedAt: await $.clock.now() }
  await save($)
  armWait($, WAIT_MS + 1_000)
}

async function markerFacts($: Dollar, root: string, p: Pending): Promise<MarkerFacts> {
  const markerAbs = joinPath(root, p.markerPath)
  const marker = await $.fs.stat(markerAbs).catch(() => undefined)
  if (marker?.kind !== 'file') return {}
  const markerText = String(await $.fs.read(markerAbs).catch(() => ''))
  const target = parseMarkerText(markerText, root)
  const doc = target === undefined ? undefined : await $.fs.stat(joinPath(root, target)).catch(() => undefined)
  return {
    markerMtimeMs: marker.mtimeMs,
    markerText,
    targetMtimeMs: doc?.kind === 'file' ? doc.mtimeMs : undefined,
  }
}

// The marker is there: continue. The handoff turn ended without one, or time ran out: cancel.
async function check($: Dollar, endedTurnId: string | null): Promise<void> {
  // A session switch outside the guarded commands may have happened since this check was queued.
  await syncSession($)
  const p = pending
  if (!p || p.phase !== 'writing') return
  const root = await $.session.root()
  const facts = await markerFacts($, root, p)
  // A /clear the mod did not run may have taken the handoff over meanwhile.
  if (pending !== p) return
  const verdict = judgeMarker(facts, p.startedAt, root)
  const late = lateness(p, await $.clock.now())
  const isWriteTurnOver = endedTurnId !== null && endedTurnId === p.writeTurnId
  if (p.cancelled === true) {
    await settleCancelled($, root, p, verdict.kind === 'ready' ? verdict.path : undefined, facts, isWriteTurnOver || late !== null)
    return
  }
  if (verdict.kind === 'ready') {
    let fallbackReason: string | undefined
    if (isSessionMarker(p.markerPath)) {
      const next = parseNewSession(facts.markerText ?? '')
      if (next.kind === 'started') {
        await continueElsewhere($, root, p, verdict.path, next.id)
        return
      }
      if (next.kind === 'unclear') {
        // A new session may be running: clearing and resuming here would make two continue the work.
        await stopUnclear($, root, p, verdict.path, next.reason)
        return
      }
      // An explicit none (a terminal, a refusal): today's clear flow, with the reason reported.
      fallbackReason = next.reason
    }
    // From here on the owner's /clear is answered by the mod (the command.run hook on `clear`).
    const taken: Pending = {
      ...p,
      phase: 'clearing',
      handoffPath: verdict.path,
      ...(fallbackReason === undefined ? {} : { fallbackReason }),
    }
    pending = taken
    await continueFresh($, root, taken)
    return
  }
  if (pending === p && (isWriteTurnOver || late !== null)) await cancel($, cancelText(verdict, late, p.markerPath))
}

// A session handoff the owner cancelled while its turn ran: the turn's marker says whether the new
// session started before the turn saw the cancel file. Nothing is cleared or resumed either way.
async function settleCancelled(
  $: Dollar,
  root: string,
  p: Pending,
  handoffPath: string | undefined,
  facts: MarkerFacts,
  isOver: boolean,
): Promise<void> {
  if (handoffPath === undefined) {
    // No marker: the turn ended without one, or the wait ran out; the cancel already reported.
    if (!isOver) return
    waitTimer?.cancel()
    waitTimer = null
    pending = null
    isArmed = true
    await save($)
    return
  }
  const next = parseNewSession(facts.markerText ?? '')
  if (next.kind === 'unclear') {
    await stopUnclear($, root, p, handoffPath, next.reason)
    return
  }
  waitTimer?.cancel()
  waitTimer = null
  await removeMarker($, joinPath(root, p.markerPath))
  await removeIfPresent($, joinPath(root, noteFileFor(p.oldSessionId)))
  await removeIfPresent($, joinPath(root, cancelFileFor(p.oldSessionId)))
  pending = null
  if (next.kind === 'started') {
    // The work goes on there; this conversation stays quiet (the skill's 4f) and is not armed again.
    isArmed = false
    report($, cancelledStartedText(next.id, handoffPath))
  } else {
    isArmed = true
    report($, cancelledStayText(handoffPath))
  }
  await save($)
}

async function removeMarker($: Dollar, path: string): Promise<void> {
  const isRemoved = await $.process
    .run(['python', '-I', '-c', 'import os, sys; os.remove(sys.argv[1])', path], { timeoutMs: PROCESS_TIMEOUT_MS })
    .then(
      result => result.exitCode === 0,
      () => false,
    )
  // No Python, or the delete failed: an empty marker names nothing.
  if (!isRemoved) await $.fs.write(path, '').catch(() => undefined)
}

async function continueFresh($: Dollar, root: string, p: Pending): Promise<void> {
  waitTimer?.cancel()
  waitTimer = null
  await save($)
  // The marker has said all it had to: it goes while the handed-off session is still the open one.
  await removeMarker($, joinPath(root, p.markerPath))
  if (isSessionMarker(p.markerPath)) await removeIfPresent($, joinPath(root, noteFileFor(p.oldSessionId)))
  await clearAndResume($)
}

// The handoff turn started a new session that continues the work: nothing is cleared here and no
// resume line is sent; this session is left as it is, for reading.
async function continueElsewhere($: Dollar, root: string, p: Pending, handoffPath: string, newSessionId: string): Promise<void> {
  waitTimer?.cancel()
  waitTimer = null
  await removeMarker($, joinPath(root, p.markerPath))
  await removeIfPresent($, joinPath(root, noteFileFor(p.oldSessionId)))
  pending = null
  // No question here again: a growing context never gives the figure below the threshold that re-arms.
  isArmed = false
  report($, continuedText(newSessionId, handoffPath))
  await save($)
}

// The handoff turn's new-session line could not be trusted: nothing is cleared or sent, and the
// owner is told to check the session list.
async function stopUnclear($: Dollar, root: string, p: Pending, handoffPath: string, reason: string): Promise<void> {
  waitTimer?.cancel()
  waitTimer = null
  await removeMarker($, joinPath(root, p.markerPath))
  await removeIfPresent($, joinPath(root, noteFileFor(p.oldSessionId)))
  pending = null
  isArmed = false
  report($, unclearText(reason, handoffPath))
  await save($)
}

// A file the mod wrote beside the marker, removed only when it is there (the remover would otherwise
// leave an empty file behind).
async function removeIfPresent($: Dollar, path: string): Promise<void> {
  const found = await $.fs.stat(path).catch(() => undefined)
  if (found?.kind === 'file') await removeMarker($, path)
}

// The note file of a session handoff: the owner's note, or no file at all.
async function writeNote($: Dollar, sessionId: string, note: string): Promise<void> {
  try {
    const path = joinPath(await $.session.root(), noteFileFor(sessionId))
    if (note === '') await removeIfPresent($, path)
    else await $.fs.write(path, `${note}\n`)
  } catch (err) {
    $.ui.log(`sup-handoff: the note file was not written (${shortError(err)})`, { to: 'debug' })
  }
}

async function clearAndResume($: Dollar): Promise<void> {
  const p = pending
  if (!p || p.phase !== 'clearing' || p.handoffPath === undefined) return
  // /clear clears whichever conversation is open when it runs. `$.command.run` queues it behind
  // anything queued before, and a plugin's own command.run hooks never see its own timer-made calls
  // (measured), so this /clear cannot be stopped once queued. What keeps it on the handed-off session
  // is that the commands which switch conversations (/resume, /branch, /teleport) are refused while
  // the handoff is pending, and the owner's /clear is answered by the mod from now on. A switch some
  // other way is caught by this check and by the one after the /clear.
  const current = await $.session.id()
  if (current !== p.oldSessionId) {
    await cancel($, switchedText(p, current))
    return
  }
  clearedFrom = null
  try {
    await $.command.run({ command: 'clear' })
  } catch (err) {
    await cancel($, failureBeforeClear(`/clear не виконано (${shortError(err)})`, p.handoffPath, p.markerPath))
    return
  }
  // session.end records which session the /clear ended.
  if (clearedFrom === null) {
    await cancel($, failureBeforeClear('/clear не завершив розмову', p.handoffPath, p.markerPath))
    return
  }
  if (clearedFrom !== p.oldSessionId) {
    const ended = clearedFrom
    await cancel($, wrongClearText(p, ended))
    return
  }
  const newId = await $.session.id().catch(() => p.oldSessionId)
  enterFreshContext(newId)
  pending = { ...p, phase: 'submitting' }
  await save($)
  if (newId !== p.oldSessionId) await $.store.delete(KEY_PREFIX + p.oldSessionId).catch(() => undefined)
  await submitResume($)
}

// The fresh context starts at the configured threshold, disarmed until a figure below it.
function enterFreshContext(newId: string): void {
  sid = newId
  askAt = base
  isArmed = false
  isNextSessionDisarmed = false
}

// session.end sees the ending session's id until the /clear completes (measured), so the fresh id is
// read once it differs, waiting at most a few seconds.
async function waitForNewSession($: Dollar, oldSessionId: string): Promise<string> {
  for (let i = 0; i < NEW_SESSION_POLLS; i++) {
    const id = await $.session.id()
    if (id !== oldSessionId) return id
    await $.clock.sleep(NEW_SESSION_POLL_MS)
  }
  return $.session.id()
}

// A /clear the mod did not run (the owner's, or another plugin's) ended the conversation while its
// handoff turn was still the latest work. A written handoff is carried on as if the mod had cleared;
// otherwise the report says plainly that this /clear ended the handoff.
async function finishAfterForeignClear($: Dollar, p: Pending): Promise<void> {
  const newId = await waitForNewSession($, p.oldSessionId)
  const root = await $.session.root()
  const facts = await markerFacts($, root, p)
  const verdict = judgeMarker(facts, p.startedAt, root)
  enterFreshContext(newId)
  await $.store.delete(KEY_PREFIX + p.oldSessionId).catch(() => undefined)
  if (verdict.kind === 'ready') {
    await removeMarker($, joinPath(root, p.markerPath))
    if (isSessionMarker(p.markerPath)) await removeIfPresent($, joinPath(root, noteFileFor(p.oldSessionId)))
  }
  if (p.cancelled === true) {
    // A cancelled handoff never resumes; a new session it started anyway is still reported.
    const next = verdict.kind === 'ready' ? parseNewSession(facts.markerText ?? '') : undefined
    pending = null
    report(
      $,
      next?.kind === 'started' && verdict.kind === 'ready'
        ? cancelledStartedText(next.id, verdict.path)
        : ownClearText(verdict, p),
    )
    await save($)
    return
  }
  if (verdict.kind === 'ready') {
    let fallbackReason: string | undefined
    if (isSessionMarker(p.markerPath)) {
      const next = parseNewSession(facts.markerText ?? '')
      if (next.kind === 'started') {
        // The work goes on in the new session; this cleared context gets no resume line.
        pending = null
        report($, continuedText(next.id, verdict.path))
        await save($)
        return
      }
      if (next.kind === 'unclear') {
        pending = null
        report($, unclearText(next.reason, verdict.path))
        await save($)
        return
      }
      fallbackReason = next.reason
    }
    pending = {
      ...p,
      phase: 'submitting',
      handoffPath: verdict.path,
      ...(fallbackReason === undefined ? {} : { fallbackReason }),
    }
    await save($)
    await submitResume($)
    return
  }
  pending = null
  report($, ownClearText(verdict, p))
  await save($)
}

async function submitResume($: Dollar): Promise<void> {
  const p = pending
  if (!p || p.phase !== 'submitting' || p.handoffPath === undefined) return
  const text = resumeText(p.handoffPath, p.note)
  // A session handoff that fell back to clearing says why, in the cleared context, before the line.
  if (p.fallbackReason !== undefined) report($, fallbackText(p.fallbackReason, p.handoffPath))
  let failure: string | undefined
  try {
    // The owner asked for this handoff, so the fresh context reads the line as the owner's words.
    const result = await $.prompt.submit({ text, asUser: true })
    if (typeof result.drop === 'string') failure = `продовження відхилено (${result.drop})`
  } catch (err) {
    failure = `продовження не надіслано (${shortError(err)})`
  }
  pending = null
  if (failure !== undefined) report($, failureAfterClear(failure, text))
  await save($)
}

// The owner's /sup-handoff-now cancel, while the handoff still waits for its marker. A session-target
// handoff turn may still be running and about to start the new session: the cancel file stops it if
// it comes in time, and the handoff stays pending (cancelled) so its marker is still read at the
// turn's end, which tells whether the new session started before the cancel.
function cancelByOwner($: Dollar, p: Pending): void {
  report($, cancelledByOwnerText(p))
  if (isSessionMarker(p.markerPath)) {
    pending = { ...p, cancelled: true }
    isArmed = false
    void serial(() => save($))
    void serial(() => writeCancel($, p.oldSessionId))
    return
  }
  waitTimer?.cancel()
  waitTimer = null
  pending = null
  isArmed = true
  void serial(() => save($))
}

async function writeCancel($: Dollar, sessionId: string): Promise<void> {
  try {
    await $.fs.write(joinPath(await $.session.root(), cancelFileFor(sessionId)), 'cancelled\n')
  } catch (err) {
    $.ui.log(`sup-handoff: the cancel file was not written (${shortError(err)})`, { to: 'debug' })
  }
}

async function offer($: Dollar, percent: number, forSession: string): Promise<void> {
  let answer: string | undefined
  try {
    const target = await readTarget($)
    answer = await $.ui.ask(questionText(percent, target), { options: [HAND_OFF, NOT_NOW], header: QUESTION_HEADER })
  } catch {
    answer = undefined // dismissed: the same as Не зараз
  }
  await serial(() => settleAnswer($, answer, percent, forSession))
}

async function settleAnswer($: Dollar, answer: string | undefined, percent: number, forSession: string): Promise<void> {
  isAsking = false
  await syncSession($)
  // The answer belongs to the conversation it was asked in.
  if (sid !== forSession) return
  if (answer === HAND_OFF) {
    await beginHandoff($)
    return
  }
  askAt = askAtAfterNotNow(percent)
  await save($)
}

async function onMeasure($: Dollar, percent: number | undefined): Promise<void> {
  await syncSession($)
  const state = { askAt, isArmed, isAsking, hasPending: pending !== null, hasSurface: true }
  let decision = decideMeasure(state, percent)
  // Ask only where someone sees it: a headless run or a background session draws on no surface.
  if (decision.shouldAsk && (await $.session.surfaces()).length === 0) {
    decision = decideMeasure({ ...state, hasSurface: false }, percent)
  }
  if (decision.isArmed !== isArmed) {
    isArmed = decision.isArmed
    await save($)
  }
  if (!decision.shouldAsk || percent === undefined) return
  // Never in the middle of a turn: the question waits for the turn's end.
  if (isTurnRunning || isBackgroundBusy) {
    isAskDeferred = true
    return
  }
  isAsking = true
  heldAutoPercent = null
  if (await isAutoHandoff($)) {
    startCountdown($, percent, sid, await readTarget($))
    return
  }
  void offer($, percent, sid)
}

// ── the automatic handoff ──

async function readAutoMode($: Dollar): Promise<AutoMode> {
  try {
    const root = await $.session.root()
    return parseAutoMode(String(await $.fs.read(joinPath(root, AUTO_MODE_PATH))))
  } catch {
    return 'off'
  }
}

// Whether the mode says to hand off without asking here: always, or autopilot while this session
// owns a live AutoPilot run on the run dashboard. Anything unreadable leaves the question.
async function isAutoHandoff($: Dollar): Promise<boolean> {
  const mode = await readAutoMode($)
  if (mode !== 'autopilot') return shouldAutoHandOff(mode, false)
  try {
    const root = await $.session.root()
    const registry = String(await $.fs.read(joinPath(root, RUN_REGISTRY_PATH)))
    return shouldAutoHandOff(mode, hasLiveRun(registry, [sid, ...earlierIds]))
  } catch {
    return false
  }
}

// The countdown line stays in the transcript and as a 30 s toast; the handoff follows unless cancelled.
function startCountdown($: Dollar, percent: number, forSession: string, target: HandoffTarget): void {
  stopCountdown()
  report($, countdownText(percent, target))
  const c: Countdown = { percent, forSession, timer: null }
  c.timer = $.clock.after(COUNTDOWN_MS, () => void serial(() => endCountdown($, c)))
  countdown = c
  isAsking = true
}

function stopCountdown(): Countdown | null {
  const c = countdown
  if (c === null) return null
  c.timer?.cancel()
  countdown = null
  isAsking = false
  return c
}

// The countdown ran out: the conditions are checked again. A turn or background work in flight holds
// the handoff until the next safe turn end, where the countdown starts over; a mode that no longer
// applies asks instead.
async function endCountdown($: Dollar, c: Countdown): Promise<void> {
  if (countdown !== c) return
  countdown = null
  isAsking = false
  await syncSession($)
  if (sid !== c.forSession || pending !== null) return
  if (isTurnRunning || isBackgroundBusy) {
    heldAutoPercent = c.percent
    isAskDeferred = true
    return
  }
  if (!(await isAutoHandoff($))) {
    isAsking = true
    void offer($, c.percent, sid)
    return
  }
  await beginHandoff($)
}

// A cancelled countdown counts as Не зараз: the threshold rises 10 points above its percent.
function countdownNotNow($: Dollar, percent: number): number {
  askAt = askAtAfterNotNow(percent)
  void serial(() => save($))
  return askAt
}

// The owner's /sup-handoff-auto: writes the mode file, or shows the mode in force.
async function setAutoMode($: Dollar, args: string): Promise<string> {
  const arg = args.trim().toLowerCase()
  if (arg === '') return autoCommandText(undefined, await readAutoMode($))
  if (!isAutoMode(arg)) return AUTO_USAGE
  try {
    const root = await $.session.root()
    await $.fs.write(joinPath(root, AUTO_MODE_PATH), autoModeFile(arg, await $.clock.now()))
  } catch (err) {
    return `sup-handoff: режим не записано (${shortError(err)}).`
  }
  return autoCommandText(arg, undefined)
}

// ── the handoff target ──

async function readTarget($: Dollar): Promise<HandoffTarget> {
  try {
    const root = await $.session.root()
    return parseTarget(String(await $.fs.read(joinPath(root, TARGET_PATH))))
  } catch {
    return parseTarget(undefined)
  }
}

// The owner's /sup-handoff-target: writes the target file, or shows the target in force.
async function setTarget($: Dollar, args: string): Promise<string> {
  const arg = args.trim().toLowerCase()
  if (arg === '') return targetCommandText(undefined, await readTarget($))
  if (!isHandoffTarget(arg)) return TARGET_USAGE
  try {
    const root = await $.session.root()
    await $.fs.write(joinPath(root, TARGET_PATH), targetFile(arg, await $.clock.now()))
  } catch (err) {
    return `sup-handoff: спосіб передачі не записано (${shortError(err)}).`
  }
  return targetCommandText(arg, undefined)
}

async function startSession($: Dollar): Promise<void> {
  await syncSession($)
  void prune($).catch(() => undefined)
}

async function startFromCommand($: Dollar, note: string): Promise<void> {
  try {
    await beginHandoff($, note)
  } finally {
    isStarting = false
  }
}

// A note sent while a handoff is under way joins it, until the fresh context's first message goes out.
async function addNote($: Dollar, note: string): Promise<void> {
  const p = pending
  if (p === null || p.phase === 'submitting') {
    report($, noteTooLateText(note))
    return
  }
  const joined: Pending = { ...p, note: p.note === undefined ? note : `${p.note}\n${note}` }
  pending = joined
  await save($)
  if (isSessionMarker(joined.markerPath) && joined.phase === 'writing') await writeNote($, joined.oldSessionId, joined.note ?? '')
}

// Whether a handoff of the open conversation is under way (its record is this session's). A
// cancelled one does not count: it never clears.
async function isHandoffOpenHere($: Dollar): Promise<boolean> {
  return isHandoffHere() && (await $.session.id()) === sid
}

// A cancelled session handoff of the open conversation whose turn has not ended yet.
async function isCancelledHere($: Dollar): Promise<boolean> {
  return pending?.cancelled === true && (await $.session.id()) === sid
}

// /resume (and its alias /continue), /branch and /teleport switch the conversation (they exist in a
// terminal session; the desktop app's sessions have none of them). Refused while a handoff of this
// conversation is under way.
async function guardSwitch($: Dollar, command: string): Promise<{ text: string } | undefined> {
  return (await isHandoffOpenHere($)) ? { text: switchRefusedText(command) } : undefined
}

// The owner's (or another plugin's) /clear once the mod is clearing the context itself: answered
// by the mod, whose own /clear then ends the handed-off session and the resume line follows.
async function guardClear($: Dollar, isOwn: boolean): Promise<{ text: string } | undefined> {
  if (isOwn || pending === null || pending.phase === 'writing') return undefined
  return (await isHandoffOpenHere($)) ? { text: CLEARING_NOW_TEXT } : undefined
}

// /sup-handoff-now: cancel, a note for a handoff under way, or a new handoff.
async function handoffNowCommand($: Dollar, args: string): Promise<{ text: string }> {
  // A pending handoff of another conversation (after a switch outside the guarded commands) does
  // not block this one.
  const isHere = await isHandoffOpenHere($)
  const p = pending
  // Anything but `cancel` is the owner's note for the fresh context's first message.
  const note = args.trim()
  const here = await $.session.id()
  if (note === 'cancel') {
    // During the automatic handoff's countdown, or while it is held: the same as Не зараз.
    if (countdown !== null && countdown.forSession === here) {
      const c = stopCountdown()
      return { text: countdownCancelledText(countdownNotNow($, c?.percent ?? lastPercent ?? askAt)) }
    }
    if (heldAutoPercent !== null && isAskDeferred && here === sid) {
      const percent = heldAutoPercent
      heldAutoPercent = null
      isAskDeferred = false
      return { text: countdownCancelledText(countdownNotNow($, percent)) }
    }
    if (await isCancelledHere($)) return { text: 'sup-handoff: цю передачу вже скасовано.' }
    if (!isHere || p === null) return { text: 'sup-handoff: передачі, яку можна скасувати, немає.' }
    if (p.phase !== 'writing') return { text: 'sup-handoff: передача вже очищує контекст; її не скасувати.' }
    cancelByOwner($, p)
    return { text: isSessionMarker(p.markerPath) ? CANCELLED_SESSION_TEXT : 'sup-handoff: передачу скасовано.' }
  }
  if (await isCancelledHere($)) return { text: CANCELLED_STILL_RUNNING_TEXT }
  if (isStarting || isHere) {
    if (note !== '') {
      void serial(() => addNote($, note))
      // A session handoff's turn may already have built the new session's prompt.
      const isLate = p !== null && isSessionMarker(p.markerPath) && p.writeTurnId !== null
      return { text: isLate ? NOTE_LATE_FOR_SESSION_TEXT : NOTE_JOINING_TEXT }
    }
    return { text: `Передача вже триває: чекаю маркер ${p?.markerPath ?? MARKER_DIR}. Скасувати: /sup-handoff-now cancel.` }
  }
  // The owner's command overtakes a running countdown: the handoff starts now, with this note.
  stopCountdown()
  heldAutoPercent = null
  isStarting = true
  void serial(() => startFromCommand($, note))
  return { text: startedText(note !== '', await readTarget($)) }
}

// The engine prints a plugin's command reply after the plugin's name, so a reply never repeats it.
function unprefixed(reply: { text: string }): { text: string } {
  return { text: reply.text.replace(/^sup-handoff:\s*/, '') }
}

export const register: Register = (on, options) => {
  base = configuredAskAt(options.askAtPercent)
  askAt = base

  on('session.start', async ($, e, next) => {
    // The desktop app runs its sessions headless (isInteractive false) and attaches a desktop surface
    // later, so the command is registered everywhere and the question checks surfaces when it asks.
    await $.command
      .register({
        name: 'sup-handoff-now',
        description:
          'Передати роботу в чистий контекст зараз, через /sup-handoff; текст після команди чистий контекст отримає першим повідомленням; cancel скасовує передачу',
        argumentHint: '[cancel | нотатка]',
      })
      .catch(() => undefined)
    await $.command
      .register({
        name: AUTO_COMMAND,
        description:
          'Авто-handoff на порозі контексту: off — питати, як раніше (типово); autopilot — передавати самому ' +
          'з відліком 30 с, поки ця сесія веде живий прогін AutoPilot; always — завжди передавати самому з ' +
          'відліком 30 с. Без аргументу показує поточний режим',
        argumentHint: '[off | autopilot | always]',
      })
      .catch(() => undefined)
    await $.command
      .register({
        name: TARGET_COMMAND,
        description:
          'Куди передавати роботу: session — у нову сесію, а ця лишається для читання (типово); clear — ' +
          'очистити контекст цієї сесії й продовжити в ній. Без аргументу показує поточний спосіб',
        argumentHint: '[session | clear]',
      })
      .catch(() => undefined)
    await serial(() => startSession($))
    return next(e)
  })

  on('command.run', { command: 'sup-handoff-now' }, async ($, e) => unprefixed(await handoffNowCommand($, e.args)))

  on('command.run', { command: AUTO_COMMAND }, async ($, e) => unprefixed({ text: await setAutoMode($, e.args) }))
  on('command.run', { command: TARGET_COMMAND }, async ($, e) => unprefixed({ text: await setTarget($, e.args) }))

  // The commands that switch conversations wait until the handoff is over. A failed hook refuses
  // too while a handoff is pending, so a switch never slips past a broken guard.
  on('command.run', { command: 'resume' }, async ($, e, next) => (await guardSwitch($, e.command)) ?? next(e)).catch(
    ($, e, next) => (next.called ? next(e) : isHandoffHere() ? { text: switchRefusedText(e.command) } : next(e)),
  )
  on('command.run', { command: 'branch' }, async ($, e, next) => (await guardSwitch($, e.command)) ?? next(e)).catch(
    ($, e, next) => (next.called ? next(e) : isHandoffHere() ? { text: switchRefusedText(e.command) } : next(e)),
  )
  on('command.run', { command: 'teleport' }, async ($, e, next) => (await guardSwitch($, e.command)) ?? next(e)).catch(
    ($, e, next) => (next.called ? next(e) : isHandoffHere() ? { text: switchRefusedText(e.command) } : next(e)),
  )

  // A /clear this hook sees is not the mod's own: those never reach the mod's hooks. Checked anyway,
  // so a build that did show them would still let the mod's /clear through.
  on('command.run', { command: 'clear' }, async ($, e, next) => {
    const isOwn = e.origin.kind === 'plugin' && e.origin.name === PLUGIN
    return (await guardClear($, isOwn)) ?? next(e)
  }).catch(($, e, next) => {
    if (next.called) return next(e)
    const isOwn = e.origin.kind === 'plugin' && e.origin.name === PLUGIN
    return !isOwn && pending !== null && pending.phase !== 'writing' ? { text: CLEARING_NOW_TEXT } : next(e)
  })

  // After each main-thread turn, and when a rate-limit window moves; subagents raise no measures.
  on('session.measure', async ($, e, next) => {
    const percent = e.context?.percent
    lastPercent = percent
    void serial(() => onMeasure($, percent))
    return next(e)
  })

  // The turn that runs /sup-handoff carries the marker path in its text.
  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      isTurnRunning = true
      const p = pending
      if (p?.phase === 'writing' && p.writeTurnId === null && e.text.includes(p.markerPath)) {
        pending = { ...p, writeTurnId: e.turnId }
        const turnId = e.turnId
        void serial(() => markWriteTurn($, turnId))
      }
    }
    return next(e)
  })

  // A main-thread turn ended: the marker may be there, and a deferred question may be asked. A
  // subagent's end is not checked: the main turn may still be running, and /clear must wait for it.
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      isTurnRunning = false
      if (pending?.phase === 'writing') {
        const turnId = e.turnId
        $.clock.after(0, () => void serial(() => check($, turnId)))
      }
      if (isAskDeferred) {
        isAskDeferred = false
        const percent = lastPercent
        $.clock.after(0, () => void serial(() => onMeasure($, percent)))
      }
    }
    return next(e)
  })

  // The main turn's end, with the background work still in flight. A question held back by that work
  // is asked at the first end that lists none (a finished job's notification runs a turn, so one comes).
  on('classic.Stop', async ($, e, next) => {
    isBackgroundBusy = (e.background_tasks ?? []).length > 0
    if (isAskDeferred && !isTurnRunning && !isBackgroundBusy) {
      isAskDeferred = false
      const percent = lastPercent
      $.clock.after(0, () => void serial(() => onMeasure($, percent)))
    }
    return next(e)
  })

  // Runs inside the /clear's own dispatch, so it never waits on the queue.
  on('session.end', async ($, e, next) => {
    if (e.reason === 'clear') clearedFrom = e.sessionId
    if (e.reason === 'clear' && e.sessionId) earlierIds = [e.sessionId, ...earlierIds.filter(id => id !== e.sessionId)].slice(0, 16)
    if (e.reason === 'clear' || e.reason === 'resume') isNextSessionDisarmed = true
    const p = pending
    if (e.reason === 'clear' && p?.phase === 'writing' && e.sessionId === p.oldSessionId) {
      // The mod runs /clear only after leaving 'writing', so this /clear is the owner's or another
      // plugin's: the handoff is taken over from here.
      pending = null
      waitTimer?.cancel()
      waitTimer = null
      // From a timer, after this /clear's dispatch.
      $.clock.after(0, () => void serial(() => finishAfterForeignClear($, p)))
    }
    return next(e)
  })
}
