---
name: sup-spec
description: "Use when the user has an idea but isn't sure which design path it takes, e.g. \"/sup-spec <idea>\", \"help me spec this\", \"where does this go?\". The front door of the dev pipeline: it reads the project context, runs a short interview, and ROUTES to the right starting skill. It writes no design doc itself. For a known greenfield feature go straight to /sup-design-feature; a rework /sup-improve; a bug /sup-diagnose."
argument-hint: "<one-line idea or goal> [--depth easy|medium|hard]"
allowed-tools: Read, Grep, Glob, AskUserQuestion
---

When invoked as `/sup-spec <one-line idea>`:

`/sup-spec` is a **thin interview-and-route** skill, the single front door the flow otherwise lacks.
It is NOT a monolith that runs every phase: the phases are standalone, gated, and `/clear`-separated
(see [`.claude/docs/development-workflow.md`](../../docs/development-workflow.md)). This skill's whole
job is to read the context, ask enough to know the SHAPE of the work, and hand off to the one phase
skill that should start it. **It writes no `design.md`, no fix-plan, nothing.** It picks the entry.

## Phase 1: Read context FIRST (the read-context-then-interview inversion)

Before asking anything, load the ground so every question is anchored in a real constraint (a mature
codebase's best questions are context-grounded, not idea-only):

1. Read the project's context anchor if present (e.g. `wiki/index.md`, a top-level README, or `production/session-state/active.md`).
2. From the idea, guess the affected area(s) and read the relevant domain index / module docs. If unclear, skim the project map to find them.
3. Skim `docs/tasks/` and any roadmap for an adjacent or in-flight feature this idea overlaps (so you route a rework to `/sup-improve`, not a greenfield design).

Capture the user's idea **verbatim** as the immutable baseline; do not paraphrase it into your own guess.

## Phase 2: Resolve the depth dial (the opening question)

Resolve the interview-depth level per [`.claude/docs/interview-depth.md`](../../docs/interview-depth.md):
if `--depth=` was passed, use it silently; else ask ONE opening `AskUserQuestion` (phrased per
[`.claude/docs/ask-style.md`](../../docs/ask-style.md), default medium). State what the level will do
to the run. This level is passed through to whichever skill you route to (`--depth=<level>`).

## Phase 3: Interview to find the shape (short, grounded)

Ask the minimum that disambiguates the ROUTE (not the full design, that's the routed skill's job). One
question at a time, each grounded in a loaded constraint, each via `AskUserQuestion` with glossed
options. You are deciding among five shapes:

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
| Rework / extension | `/sup-improve <feature + goal> --depth=<level>` | mandatory context preload, investigate-before-change |
| Bug / suspicious behavior | `/sup-diagnose <behavior>` | spec-first, plan-only or land-it |
| Standard content item | your project's scaffold skill (this template ships none) | the small-item implement endpoint |
| Trivial mechanical edit | just do it, then `/sup-build` + `/sup-commit` | no spec |

If the route is non-trivial, remind the user that the routed skill STOPS for approval before any
implementation, and that a `/clear` is appropriate before entering it (the next phase re-reads from
disk, per the file-is-memory discipline).

## Rules

- **Route, don't build.** This skill produces no `design.md`. If you find yourself writing design
  sections or calling a phase skill's internals, stop — you have drifted into the routed skill's job.
- **Context before questions.** Always read the project context anchor + the relevant domain index
  before the first question. An ungrounded interview asks generic questions and misses the constraints
  where the valuable decisions live.
- **Capture the idea verbatim.** Persist the user's one-liner as given; the routed skill deep-dives
  from that baseline, not from your reconstruction.
- **One question at a time**, each glossed and explained per `ask-style.md`. Depth tunes the count,
  never the clarity.
- **Pass the depth through.** Whatever level you resolved goes to the routed skill as `--depth=`.
