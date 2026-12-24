// The sup-run-progress state contract: what the mod keeps in $.state, and the shapes the
// band and the pane draw from. Field meanings follow the run dashboard's state file
// (tools/run_dashboard/README.md); the mod keeps only what it draws.

/** One stage of the run's road, as the state file records it. */
export type RunStage = {
  id: string
  status: string
  startedAt?: string
  finishedAt?: string
  note?: string
  /** A non-AutoPilot flow's own stage name and progress weight (run_state.py flows.json). */
  label?: string
  weight?: number
}

/** One unit of the task map: a `tasks` row of the state file. */
export type RunUnit = {
  id: string
  title: string
  wave: number
  zone: string[]
  status: string
  startedAt?: string
  finishedAt?: string
  repairs: number
  handoffs: number
}

/** The open wait for the owner (`run_state.py ask`). */
export type RunWait = { kind?: string; note?: string; since?: string }

/** A closed wait; only its two stamps matter to the clocks. */
export type RunWaitSpan = { since?: string; until?: string }

/** One line of the blind acceptance check; `drift` marks a disagreement with the ledger. */
export type RunFinding = { text: string; drift: boolean }

/** The live coverage counters of the owner's requirements. */
export type RunRequirements = { total: number; done: number; dropped: number; deferred: number }

/** What the mod keeps of one run's state.js. */
export type RunState = {
  runId?: string
  slug?: string
  title: string
  startedAt?: string
  updatedAt?: string
  finishedAt?: string
  waiting: RunWait | null
  waits: RunWaitSpan[]
  stages: RunStage[]
  tasks: RunUnit[]
  requirements: RunRequirements | null
  blind: { findings: RunFinding[] } | null
}

/** The run on show: which one, whether this session started it, its last good state. */
export type RunPick = {
  runId: string
  title: string
  isOwn: boolean
  state: RunState | null
}

/** Everything the band and the pane draw from; each poll writes it. */
export type RunView = {
  pick: RunPick | null
  /** When the poll ran, in `$.clock.now()` milliseconds: the clocks are drawn at this time. */
  now: number
  /** A short inline error, or null. */
  error: string | null
}

declare module 'claude-code' {
  interface PluginState {
    'sup-run-progress': {
      view: RunView
      isHidden: boolean
      /** Session ids this process had before a /clear: a run they started is still ours. */
      ownIds: string[]
    }
  }
}
