# Ambiguity checks, probing frames + ambiguity classes + the forbidden-token list

> **Reference-only.** Not a skill. The content layer of the question engine. Read by the
> `/sup-design-feature` / `/sup-improve` interview front, by the `/sup-design-review` ambiguity sweep, and (the
> load-bearing consumer) by the [`design-clarifier`](../agents/design-clarifier.md) agent, which
> re-reads the `design.md` itself and runs these classes. The *mechanics*
> (one-question-at-a-time, the 3-state close, cite-or-drop) are engine-agnostic and live in
> [`ask-style.md`](./ask-style.md) + [`socratic-loop.md`](./socratic-loop.md); only the *content*
> below is domain-facing.

The north star for a solo dev: not "could two engineers build different things?" but **"where would
I-in-three-months build something different than I-now intended?"** The design doc must survive a
context wipe.

## Part 1, the probing frames (interview lenses, never named to the owner)

These are lenses for the skill, not labels for the owner. Never announce "now I'll run a premortem".
Each frame is a way to turn a real loaded constraint into a position-forcing question. Quality gate:
**if a lens produces a question you can't reduce to 2 to 4 concrete options, it's not ready, pick a
different lens** rather than asking it open-ended. Ground every frame in a real constraint from the
loaded context (the session-start context + the relevant domain doc), not a generic worry.

| Frame | Framed phrasing (starter) | Surfaces |
|---|---|---|
| **PREMORTEM** | "This feature ships and users hate it / this change tanks the latency budget. Six months out, why did it fail?" | the failure mode the design is avoiding (UX vs perf vs scope) |
| **SECOND-ORDER** | "It works and traffic doubles. What query / cache / queue cost buckles first?" | the unpriced cost of success at scale |
| **NAIVE LISTENER (the USER)** | "A first-time user hits this cold. What do they misread first?" | insider framing the user can't decode |
| **INVERSION** | "Background job vs inline call? Synchronous write vs eventual? Config-driven vs hardcoded?" | whether the shape is a real choice or an unexamined default |
| **COST-OF-WAITING** | "Ship it unoptimized now vs after a profiling pass, what's the real cost of the shortcut?" | false urgency vs a real budget risk |
| **BUDGET-FIT** | "Where does this land against the stated latency / memory / throughput budget?" | the performance envelope, the NFR floor |
| **INVARIANT-CHECK** | "Does this touch a persisted schema / a public API / an auth boundary / user input, and does it respect the project's always-on rules?" | a silent always-on-invariant violation, turned into question ammunition |

**Frame picker** (match the lens to the idea, don't run all seven in order): vague feature ->
naive-listener (force a crisp user-facing one-liner) + inversion; ambitious / at-scale -> premortem +
second-order + budget-fit; "ship now?" -> cost-of-waiting; anything touching a schema / API / auth /
input -> invariant-check. A solo dev IS every stakeholder, so the "other person" frame is re-routed
through the **user** (or the **production environment as adversary**).

## Part 2, the eight ambiguity classes (priority-ordered)

Priority for the merge (highest build-divergence first):
**conflicting-requirement > under-specified-AC > unmeasured-NFR (perf/budget) > undefined-term > missing-actor > scope-creep > vague-term > unstated-assumption.**

### 1. conflicting-requirement
- **Spot it:** two statements that can't both hold, e.g. "strongly consistent reads" in goals vs "eventually consistent replica" in the data section; or a responsiveness goal vs a batching cap. Highest priority, a conflict poisons everything downstream.
- **Resolve it:** name both lines verbatim, ask which wins, rewrite the loser (or fence it with a non-goal). Never leave both standing.

### 2. under-specified-AC
- **Spot it:** a user-observable acceptance criterion silent on the failure / edge branch: request times out, no record found, input malformed, quota exceeded, concurrent edit, session expired, downstream dependency down. The extreme case: a stated behavior with NO AC at all.
- **Resolve it:** ask which branch is missing, add a sibling AC in observable Given/When/Then. Keep it user-language, no class / module / table names (that mapping lives in the Implementation section, see Part 3).

### 3. unmeasured-NFR (perf/budget)
- **Spot it:** a perf / UX row with no number, "should be fast", "performant", "scalable".
- **Resolve it (actionable, not bureaucratic):** force a target measured against a stated budget (p99 latency <= N ms, memory <= N MB, throughput >= N req/s) via the project's profiling/benchmark tool. Or an OQ with `resolve-by: before the perf pass`. A bare adjective is **never** acceptable: force a number now or an OQ. The resolve path points at a real tool, so "force a number" is a next action, not paperwork.

### 4. undefined-term
- **Spot it:** a domain noun not defined in the knowledge base or not a real, settled identifier, used as if agreed. A homonym waiting to fork (account, session, item, owner, all collide, see the project glossary).
- **Resolve it:** reconcile to the canonical source NOW. A named entity -> confirm / add to the schema or the domain doc; a domain concept -> the knowledge-base page; a tuning value -> the config/defaults reference. Never invent the definition inline.

### 5. missing-actor
- **Spot it:** a flow that names no triggering system (which service / handler / job / state drives it?). NB: the actor is often ONE (the single user) or non-human (a scheduler, a webhook, a background worker, a batch job), don't force a user-story-per-role.
- **Resolve it:** name the triggering system, or confirm it's out of scope.

### 6. scope-creep
- **Spot it:** a "while I'm here" that exceeds the design's XS/S/M size and isn't fenced by an explicit non-goal (a second subsystem, an extra system touched). Two passes-of-yourself would disagree on whether it's in.
- **Resolve it:** ask in-or-out. In -> trace to a goal (may warrant re-sizing). Out -> add an explicit non-goal so it stops resurfacing. Never silently in.

### 7. vague-term
- **Spot it:** "fast / smooth / responsive / snappy / clean" with no number or concrete reference.
- **Resolve it:** force a number or a concrete reference (a named existing behavior it should match); else an OQ. Never leave the adjective.

### 8. unstated-assumption
- **Spot it:** load-bearing unsaid facts: "the record already exists", "the flag is already registered", "the caller already holds the lock", "the field is already indexed", "the schema already has room".
- **Resolve it:** surface it, pin it as a Constraints line / non-goal, or defer with where-it-lands if it's a real unknown.

## Part 3, the forbidden-token list (the WHAT/HOW leak detector)

The mechanism keeps the user-facing design layer free of implementation internals, so a behavior reads
as intent, not implementation. The `design-critic` agent's F6 lens runs this as a backstop.

- **Forbidden in a user-facing acceptance criterion:** internal class / type names, specific
  function / module names, exact table / column names, config-key literals, internal file paths.
- **Allowed:** the user-observable behavior in business / product language.
- **Worked contrast:** write *"When the user's balance hits zero, the purchase button disables and the
  empty-balance message shows"* NOT *"`PurchaseController` checks `account.balance <= 0` and returns
  `403`"*. The class / function / table / config mapping belongs in an `## Implementation` section of
  `design.md`, never in the AC.

F6 doubles as an **automated always-on-invariant linter for design docs**: a data design that ignores
the migration/versioning plan, an identifier hardcoded where the project requires a constant/enum, a
handler missing a required error path, an input path with no validation, a UI AC with a hardcoded
magic value, or code placed where the project's layout rules forbid it, is flagged the same way an
implementation leak in an AC is flagged.

## Part 4, how a finding closes (the 3-state machine, mirror of the 4-state walk)

Every ambiguity finding ends in exactly one of three states, none dangling:

- **Resolve now** -> the design is edited in its native section; record `before -> after` in the edits-log.
- **Defer** -> an Open-Questions row: `- [ ] <question>? Default now: <X>. Lands in: <a roadmap "Later" row | a TODO | Risks>. Resolve by: <stage trigger or date>.` Where-it-lands + resolve-by are mandatory (missing either -> re-ask once, else the finding stays unresolved, never silently dropped).
- **Not an ambiguity** (false positive, e.g. a term already in the knowledge base, a number already present the sweep misread) -> drop it, no edit.

The honesty floor: a genuinely open point is **deferred** with a where-it-lands, not guessed. Better an
honest OQ row than a fabricated AC. An adversary that invents problems is worse than none.
