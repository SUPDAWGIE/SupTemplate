---
name: sup-spec
description: "Use when the user has an idea but the path is unclear, e.g. \"/sup-spec <idea>\", \"help me spec this\", \"where does this go?\". Clarifies the idea and routes it; writes no design doc. A known greenfield feature goes to /sup-design-feature, a rework to /sup-improve, a bug to /sup-diagnose."
argument-hint: "<one-line idea or goal> [--depth easy|medium|hard]"
allowed-tools: Read, Grep, Glob, AskUserQuestion
---

When invoked as `/sup-spec <one-line idea>`:

`/sup-spec` is a **thin interview-and-route** skill, the single front door the flow otherwise lacks.
It is NOT a monolith that runs every phase: the phases are standalone, and a context reset between
them is optional (see [`.claude/docs/development-workflow.md`](../../docs/development-workflow.md)).
This skill's whole job is to read the context, ask enough to know the SHAPE of the work, and hand off
to the one phase skill that should start it. **It writes no `design.md`, no fix-plan, nothing.** It
picks the entry.

## Phase 1: Read context FIRST (the read-context-then-interview inversion)

Before asking anything, load the ground so every question is anchored in a real constraint (a mature
codebase's best questions are context-grounded, not idea-only).

Read the relevant system page or the current implementation. Use the wiki index (or semantic
retrieval, when the project has it) only when the owning system is unclear. Check adjacent
`docs/tasks/` records only when an overlap is plausible (so a rework routes to `/sup-improve`, not a
greenfield design). Do not preload every index, the roadmap or recent-context caches for every idea.

Capture the user's idea **verbatim** as the immutable baseline; do not paraphrase it into your own guess.

## Phase 2: Resolve the depth dial

Resolve the interview-depth level per [`.claude/docs/interview-depth.md`](../../docs/interview-depth.md):
if `--depth=` was passed, use it silently; otherwise use medium unless the preference materially
changes the work and is unclear. Ask only then, with one `AskUserQuestion` phrased per
[`.claude/docs/ask-style.md`](../../docs/ask-style.md), and state what the level will do to the run.
This level is passed through to whichever skill you route to (`--depth=<level>`).

## Phase 3: Interview to find the shape (short, grounded)

Ask the minimum that disambiguates the ROUTE (not the full design, that's the routed skill's job). Skip
any question the user or the loaded evidence already answers. Ask in rounds (`ask-style.md`): questions
whose answers do not depend on each other go together, up to four; one that depends on an earlier answer
waits for the next round. Each is grounded in a loaded constraint and asked via `AskUserQuestion` with
glossed options. You are deciding among five shapes:

- **Greenfield feature** — a system that does not exist yet.
- **Rework / extension** — an existing system gains or changes behavior (you found its `design.md` / doc in Phase 1).
- **Bug / suspicious behavior** — something already built misbehaves.
- **Standard content item** — one item that fits an existing pattern and is invariant-clean (no new schema, no data-version bump, no novel mechanic). **This template ships no scaffold skill by default** — route to your project's scaffold skill if it has one.
- **Trivial mechanical edit** — a one-value tweak or rename; no spec at all.

Use the probing frames from [`.claude/docs/ambiguity-checks.md`](../../docs/ambiguity-checks.md)
sparingly, only as far as needed to tell these apart. If two questions in a row land on "Other" or
"I don't know", switch to one open text question ("In your own words, what's the smallest version of
this that would be worth shipping?") then resume.

## Phase 4: Route (the handoff, no artifact)

Announce the chosen route in one line, then hand off by instructing the user / running the next skill:

| Shape | Route to | Why |
|---|---|---|
| Greenfield feature | `/sup-design-feature <name> --depth=<level>` | the design spine |
| Rework / extension | `/sup-improve <feature + goal> --depth=<level>` | relevant context, investigate-before-change |
| Bug / suspicious behavior | `/sup-diagnose <behavior>` | spec-first, plan-only or land-it |
| Standard content item | your project's scaffold skill (this template ships none) | the small-item implement endpoint |
| Trivial mechanical edit | make the authorized edit and run the relevant checks; commit only when requested | no spec |

When the user asked for end-to-end delivery rather than a design stop, `/sup-autopilot` carries the
routed lane. Honor the routed skill's plan-only boundary and semi-mode design approval, and preserve
any implementation authorization the user already gave; do not ask for it again. A `/clear` before
the next phase is optional, worth it when context pressure warrants a handoff (the next phase
re-reads from disk).

## Rules

- **Route, don't build.** This skill produces no `design.md`. If you find yourself writing design
  sections or calling a phase skill's internals, stop — you have drifted into the routed skill's job.
- **Context before questions.** Read only what grounds the material unknowns. An ungrounded interview
  asks generic questions and misses the constraints where the valuable decisions live; an
  over-loaded one burns context on pages the idea never touches.
- **No question quota.** Ask only what changes the route; skip what the user or the evidence already
  settled.
- **Capture the idea verbatim.** Persist the user's one-liner as given; the routed skill deep-dives
  from that baseline, not from your reconstruction.
- **Ask in rounds**, each question glossed and explained per `ask-style.md`. Depth tunes the count,
  never the clarity.
- **Pass the depth through.** Whatever level you resolved goes to the routed skill as `--depth=`.
