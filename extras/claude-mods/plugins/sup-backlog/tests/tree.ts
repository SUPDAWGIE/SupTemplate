// An in-memory file tree for the tests, the "temp tree" the mod reads through $.fs. A test builds
// one per case, hands it to `serve`, and the hooks it registers stand for the engine's file system:
// list, read, exists and stat answer from the tree, and write and process.run refuse and count,
// because the mod must never reach either. The tests run without a real file system or process.
import type { On } from 'claude-code'

export type Entry = string | { text: string; mtimeMs?: number }
type Stored = { text: string; mtimeMs: number }
export type ListedEntry = { name: string; kind: 'file' | 'dir'; size: number; mtimeMs: number; isLink: boolean }

/** The engine hands paths on in the platform's spelling: backslashes on Windows. */
const slashed = (path: string): string => path.replace(/\\/g, '/').replace(/\/+/g, '/').replace(/\/$/, '')

export class Tree {
  readonly files = new Map<string, Stored>()
  private readonly dirs = new Set<string>()

  constructor(
    readonly root: string,
    /** The modification time of an entry that names none. */
    private readonly defaultMtimeMs: number,
  ) {}

  /** Adds a file (its folders come with it) or replaces it. */
  put(path: string, entry: Entry): this {
    const text = typeof entry === 'string' ? entry : entry.text
    const mtimeMs = typeof entry === 'string' ? this.defaultMtimeMs : (entry.mtimeMs ?? this.defaultMtimeMs)
    this.files.set(this.rel(path), { text, mtimeMs })
    return this
  }

  /** Adds an empty folder. */
  mkdir(path: string): this {
    this.dirs.add(this.rel(path))
    return this
  }

  remove(path: string): this {
    this.files.delete(this.rel(path))
    return this
  }

  /** The tree's own spelling of a path: relative to the root, forward slashes. */
  rel(path: string): string {
    const flat = slashed(path)
    const root = slashed(this.root)
    if (flat.toLowerCase() === root.toLowerCase()) return ''
    return flat.toLowerCase().startsWith(`${root.toLowerCase()}/`) ? flat.slice(root.length + 1) : flat
  }

  isDir(path: string): boolean {
    const dir = this.rel(path)
    if (dir === '' || this.dirs.has(dir)) return true
    const prefix = `${dir}/`
    for (const key of this.files.keys()) if (key.startsWith(prefix)) return true
    for (const key of this.dirs) if (key.startsWith(prefix)) return true
    return false
  }

  exists(path: string): boolean {
    return this.files.has(this.rel(path)) || this.isDir(path)
  }

  read(path: string): string | undefined {
    return this.files.get(this.rel(path))?.text
  }

  stat(path: string): { kind: 'file' | 'dir'; size: number; mtimeMs: number; isLink: boolean } | undefined {
    const file = this.files.get(this.rel(path))
    if (file) return { kind: 'file', size: file.text.length, mtimeMs: file.mtimeMs, isLink: false }
    return this.isDir(path) ? { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } : undefined
  }

  /** What `$.fs.list` reports for a folder; undefined when there is no such folder. */
  list(path: string): ListedEntry[] | undefined {
    if (!this.isDir(path)) return undefined
    const dir = this.rel(path)
    const prefix = dir === '' ? '' : `${dir}/`
    const seen = new Map<string, ListedEntry>()
    for (const [key, file] of this.files) {
      if (!key.startsWith(prefix)) continue
      const rest = key.slice(prefix.length)
      const slash = rest.indexOf('/')
      if (slash < 0) {
        seen.set(rest, { name: rest, kind: 'file', size: file.text.length, mtimeMs: file.mtimeMs, isLink: false })
      } else {
        const name = rest.slice(0, slash)
        if (!seen.has(name)) seen.set(name, { name, kind: 'dir', size: 0, mtimeMs: 0, isLink: false })
      }
    }
    for (const key of this.dirs) {
      if (!key.startsWith(prefix) || key === dir) continue
      const name = key.slice(prefix.length).split('/')[0] ?? ''
      if (name !== '' && !seen.has(name)) seen.set(name, { name, kind: 'dir', size: 0, mtimeMs: 0, isLink: false })
    }
    return [...seen.values()].sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
  }
}

export function makeTree(root: string, files: Record<string, Entry>, defaultMtimeMs: number, dirs: string[] = []): Tree {
  const tree = new Tree(root, defaultMtimeMs)
  for (const [path, entry] of Object.entries(files)) tree.put(path, entry)
  for (const dir of dirs) tree.mkdir(dir)
  return tree
}

/** What the mod asked of the world, counted by the hooks `serve` registers. */
export type Traffic = {
  /** Every folder listed, root-relative. */
  lists: string[]
  /** Every file read, root-relative. */
  reads: string[]
  /** Every file the mod tried to write: must stay empty. */
  writes: string[]
  /** Every process the mod tried to run: must stay empty. */
  processes: string[][]
  /** Paths (root-relative) whose read or listing rejects, as an unreadable drive does. */
  failing: Set<string>
}

/**
 * Registers the hooks that answer `$.fs` (and refuse `$.fs.write` and `$.process.run`) from the tree.
 * A path in `traffic.failing` rejects when read or listed, the way a disk error does.
 */
export function serve(on: On, tree: Tree): Traffic {
  const traffic: Traffic = { lists: [], reads: [], writes: [], processes: [], failing: new Set() }
  const fails = (path: string): boolean => traffic.failing.has(tree.rel(path))
  on('fs.exists', (_$, e) => ({ value: tree.exists(e.path) }))
  on('fs.list', (_$, e) => {
    traffic.lists.push(tree.rel(e.path))
    if (fails(e.path)) return { deny: `EIO: i/o error, scandir '${e.path}'` }
    const entries = tree.list(e.path)
    return entries === undefined ? { deny: `ENOENT: no such directory '${e.path}'` } : { value: entries }
  })
  on('fs.read', (_$, e) => {
    traffic.reads.push(tree.rel(e.path))
    if (fails(e.path)) return { deny: `EIO: i/o error, read '${e.path}'` }
    const text = tree.read(e.path)
    return text === undefined ? { deny: `ENOENT: no such file '${e.path}'` } : { value: text }
  })
  on('fs.stat', (_$, e) => {
    const stat = tree.stat(e.path)
    return stat === undefined ? { deny: `ENOENT: no such file '${e.path}'` } : { value: stat }
  })
  on('fs.write', (_$, e) => {
    traffic.writes.push(tree.rel(e.path))
    return { deny: 'the test refuses every write: the mod is read-only' }
  })
  on('process.run', (_$, e) => {
    traffic.processes.push([...e.argv])
    return { deny: 'the test refuses every process: the mod reads files only' }
  })
  return traffic
}
