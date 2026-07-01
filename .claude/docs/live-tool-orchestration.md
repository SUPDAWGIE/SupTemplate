# Live-Tool Orchestration

How to drive an **external live, stateful tool** — a running application, a live editor, a database
session, a browser, a hardware device — when that tool is a serialized, single-driver resource
reached over MCP or a CLI. The pattern below is domain-neutral; fill in the specific tool and its
commands per project.

The five principles: **single driver, delegate the loop, verify-don't-trust, persist-before-restart,
structured handback.** They hold whether the tool is a GUI editor, a REST-ish local server, a
long-lived REPL, or a piece of hardware.

## 1. Single live tool = single driver (HARD RULE)

A running live tool + its control channel (an MCP endpoint, a CLI session, a socket) is ONE
serialized resource. Exactly ONE task may drive it at a time. Anything that issues commands to it —
MCP tool calls, CLI drivers, a build that attaches to it, a query in its session — is "tool-driving."

- NEVER run two tool-driving tasks concurrently against the same instance. A second driver's requests
  silently hit the wrong state or collide mid-mutation, and a "save/commit" from one can race the
  other's edits.
- If you need a second concurrent stream of work, it MUST be non-tool (file authoring, git,
  syntax checks, doc/research). Those don't collide.
- Two instances on two channels is a spike, not a default. Treat single-driver as fixed until such a
  spike lands a documented result.

## 2. Delegate the loop to ONE owner subagent

Delegate the entire tool loop to ONE subagent that owns the tool in ITS OWN context. The subagent runs
the self-contained cycle: mutate -> apply/build -> observe (capture / query / read output) -> iterate,
and returns only a structured handback.

Why delegate instead of driving inline:

- **Context economy.** The observe/iterate cycle burns thousands of tokens per loop (large outputs,
  screenshots, log tails, command acks). Keeping it in a subagent's context saves the orchestrator's
  window for the parts that need the whole picture.
- **Serialization is explicit.** One named owner makes "who holds the tool" a visible fact, not an
  accident.

While the tool is locked to that owner, run NON-tool workflows in PARALLEL: design docs, audits, code
review of unchanged source, doc authoring, research. They never collide because none of them touch the
tool. This is the throughput win: the tool serializes, everything else fans out.

Brief the owner subagent with: the exact target (a spec or expected end-state), the artifacts in
scope, the apply-vs-hot-reload expectation, and the handback schema below. It does not inherit this
conversation, so the brief must stand alone.

## 3. Mandatory verification contract (verify, don't trust)

A self-reporting subagent can ship wrong work it believes is correct, and a live tool's own read-back
can lie (it reports the requested value, not the persisted one; a cache masks the real state). So:

- **Re-observe, don't trust the tool's read-back.** "Done" is NOT the subagent saying done, and it is
  NOT the tool echoing back the value you just wrote. "Done" requires an **independent re-observation**
  of the actual resulting state against the target: re-run the query, re-capture the output, re-read
  the file the tool wrote — through a *different* path than the one that made the change.
- **Walk an explicit checklist.** Whatever the tool produces (a rendered view, a query result, a
  generated file), compare it row-by-row against the acceptance target, writing MATCH / OFF per row. If
  any row is OFF, the work is NOT done: send it back (or fix it) and re-verify.
- **The subagent's own output is evidence, not a verdict.** Its prose "matches the spec" is never
  sufficient; the orchestrator re-walks the checklist independently.
- If the orchestrator cannot get the after-observation (tool handed back, no artifact on disk), the
  work is UNVERIFIED. Send it back; do not accept on the strength of the prose report.

## 4. Persist before restart (the save-before-kill rule)

Before the owner subagent returns, or the tool is restarted / force-killed:

- **Persist first.** Every mutation may leave state dirty in the tool's memory. An unsaved
  force-close loses the data OR triggers a recovery/restore prompt on next launch that stalls the
  control channel. Explicitly run the tool's save/commit/flush AND confirm it landed (a post-save
  mtime check, a re-query, an honest `saved: true` from the write path) — a console "save succeeded"
  with no independent check does NOT count. This is non-negotiable.
- **Leave the tool in a clean baseline.** Return it to the resting state the next driver expects (idle,
  not mid-run). A left-running interactive session skews the next observation; a needlessly killed tool
  costs a relaunch. Only restart when a change genuinely requires it (e.g. a change the tool can't
  hot-reload).
- **Release the lock explicitly.** The handback ending IS the lock release. The orchestrator must not
  dispatch a second tool-driving task until the owner has returned.

## 5. Handback schema (what a delegated tool-owner MUST return)

The owner returns a structured report, not "looks done." Required fields:

- **targets_touched:** the list of artifacts / items actually mutated, read FROM AUTHORITATIVE STATE
  (a manifest, a listing command), never inferred from "it looked complete." Call out any
  requested-but-dropped items loudly.
- **persisted=confirmed:** explicit save/commit confirmation with an independent check (mtime, re-query,
  or an honest write-path `true`). A bare console message does NOT count.
- **gotchas_hit:** which known traps fired this loop (a stale handle, a cached value overriding the
  live one, a reset-on-reparent quirk, a read-back that masks a null write, etc.) so the next loop
  expects them.
- **files_changed:** every artifact / file touched, with absolute paths.
- **per-item honest verdict:** for each target defect / acceptance item, MATCHES or STILL-OFF with the
  specific reason. Never a blanket "matches the spec."
- **observation paths:** absolute paths to the after-observations (captures, dumps, exported results)
  so the orchestrator can re-verify without re-driving the tool.

A handback missing `persisted=confirmed` or the per-item verdict is incomplete; treat it as not-done
regardless of the narrative.
