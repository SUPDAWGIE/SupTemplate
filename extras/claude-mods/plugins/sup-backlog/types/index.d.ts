// The sup-backlog mod's state contract: what the pane draws, as the last read of each section wrote
// it. hooks/model.ts builds these values from the files it reads; hooks/register.tsx keeps them in
// $.state so a redraw (and a hot reload) reads the last snapshot instead of reading the folders again.
// The two sections are read together, on open and on Оновити only.

/** One section's snapshot: the last good read, and the error of the latest read if it failed. */
export type Section<T> = {
  data: T | null
  /** Short owner-facing text of the latest failure; null when the latest read worked. */
  error: string | null
  /** When `data` was read (ms since the epoch); null before the first good read. */
  at: number | null
  /** A read of this section is running now. */
  isLoading: boolean
}

/** One open item: what the row names, where it lives and how old it is. */
export type Row = {
  /** Repo-relative path, forward slashes: the text "Взяти" submits. */
  path: string
  /** The short name the row draws. */
  label: string
  /** The instant the age counts from (ms since the epoch); null when no date could be found. */
  at: number | null
  /** `at` is a calendar date (local midnight), aged in whole days; else an instant, aged to the minute. */
  isDay: boolean
}

export type TaskRow = Row & {
  /** The frontmatter status that put the record in the list: wip, active, design or owner-review. */
  status: string
}

/** What one folder scan found. */
export type Listing<R extends Row> = {
  /** The open items, newest first. */
  rows: R[]
  /** False when the folder does not exist (the session was not opened at the project root, or nothing was filed yet). */
  hasFolder: boolean
  /** Entries that could not be read by name; they are neither listed nor counted. */
  unreadable: string[]
}

export type BacklogView = {
  feedback: Section<Listing<Row>>
  tasks: Section<Listing<TaskRow>>
}

/** Which sections show every row instead of the first few. */
export type Expanded = {
  feedback: boolean
  tasks: boolean
}

/** The last thing a button did, shown at the top of the pane until the next read. */
export type SentNote = {
  text: string
  /** The note reports a failure and is drawn red: a refused prompt, or a list that could not be read. */
  isError: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'sup-backlog': {
      view: BacklogView
      expanded: Expanded
      sent: SentNote | null
    }
  }
}
