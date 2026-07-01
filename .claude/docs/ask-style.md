# Ask-style, junior-friendly `AskUserQuestion` (the question constitution)

> **Reference-only.** Not a skill. Every skill that calls `AskUserQuestion`
> (`/sup-spec`, `/sup-design-feature`, `/sup-improve`, `/sup-diagnose`, `/sup-design-review`) reads this
> for the canonical shape of questions and options. The rule: an **option label is the next
> mechanical step the skill takes**, not just a name; the **description explains, in plain words,
> what will happen**, written so a first-year junior can pick correctly without a senior beside them.

> **Volume vs. style.** How **many** questions a Q&A skill asks scales with the interview-depth dial
> (easy asks few, hard asks all, see [`interview-depth.md`](./interview-depth.md)). The **per-question
> explanatory rule below is unchanged at every depth**: even a single easy-level question is glossed
> and explained in full. Depth tunes the count; it never licenses a dry question.

## The one rule that matters most

**Never ask dryly.** The most common failure is a terse, jargon-dense question (a few words plus acronyms, no context) that forces the reader to already know the project to answer. Fix it two ways, every time:

1. **Gloss every technical term inline, on first use**: the plain meaning in parentheses, right there. Not "memoize the selector" but "memoize the selector (cache its result so it isn't recomputed on every render, since it walks the whole list each call)". Not "run it in a worker" but "run it in a background worker (a separate thread/process that does the work off the request path so the main loop stays responsive)". The reader should never have to look a term up to choose.
2. **Spend the words on the WHY and the trade-off**, not the WHAT. A short label is fine; the *description* is where you explain, in plain language, what happens, what you gain and lose, and the hidden catch.

If a question reads like a config dump or a signature excerpt, it's wrong. Write it as if explaining the choice to a capable colleague who just joined and doesn't know your acronyms yet. **More explanation always beats less here**: a long, clear description is a feature, not bloat.

## Shape

- **`question`**, 3 to 4 sentences in three blocks:
  - **CONTEXT**: why this decision, what scenario to picture, what exactly we're deciding (one sentence with a concrete example, grounded in a real constraint from the loaded context: an existing API contract, a performance budget, a module that already exists).
  - **WHY IT MATTERS**: which quality goal / budget / design vector it touches; reversibility (irreversible? touches a persisted schema or public API? affects the latency budget / a data migration?); the main trade-off in play.
  - **READ OPTIONS**: a nudge to read the descriptions before choosing.
- **Each option**:
  - `label`, 1 to 5 words, **action form** = the next mechanical step: "Add a background job", "Use an idempotent upsert", "Save as an open question", "Drop it". Add "(Recommended)" to the first option when you recommend it.
  - `description`, 3 to 5 sentences with the four mandatory elements below.

## The four mandatory elements of a `description`

1. **What technically happens**: concrete names (module / endpoint / table / field / flag), not "modify the service". Not "modify the system" but "add a `retry_count` column to the `jobs` table and a `MAX_RETRIES` config, gated by the `feature.retries` flag".
2. **What you gain / what you lose**: the trade-off in plain words, **every technical term glossed**:
   - not "make it a shared cache" but "make it a shared cache (one copy of the data used by every request, cheaper memory, but you can't vary it per-request, so two callers can't see different values)".
   - not "drive it off the index" but "drive it off a database index (a lookup structure that finds matching rows without scanning the whole table, so it stays fast as the table grows, but only rows on the indexed columns benefit)".
   - not "add a per-item timer" but "add a per-item timer (a countdown stored on each record, which means a new column, plus a background sweep to act on expiry)".
3. **The skill's next mechanical step**: "I add a `## Decision` block to the design, set `size: M`, and lock the schema for the contract stage".
4. **Hidden trade-off**: if there's a condition under which the choice breaks ("only holds while the item count stays under ~10k", "in six months a schema-version bump will need a migrate-on-read path", "every existing config file has to be re-generated"), state it **right in the description**, not in a follow-up. A junior won't see that trigger on their own.

## Language

- **English throughout**, labels and descriptions. Technical identifiers stay in their original form (module names, type names, config keys, flags), they are names. The in-repo design docs are English-canonical; any localization of user-facing text is a separate pipeline, not a concern of the question engine.

## Forbidden

- Terse labels with no action form ("Yes", "Option A", "Approve" with no object).
- One-line descriptions.
- Technical terms without a gloss (idempotency, back-pressure, eventual consistency, optimistic lock, migration, denormalize).
- Trade-offs hidden in a follow-up ("if you pick this I'll later ask about X, which has complexity Y").

## Counter-example (deprecated) vs correct

```
# DON'T, opaque next step, no gloss
- label: "Worker"
  description: "Run it in a worker."

# DO, action-form label, description names the concrete step + glossed trade-off
- label: "Run it as a background job (Recommended)"
  description: "Move the work into a queued background job that a worker picks up off the request
    path, reusing the existing job runner. GAIN: the request returns immediately and stays inside
    the latency budget; the work retries automatically on transient failure. LOSE: a job is harder
    to reason about than an inline call, and the caller no longer sees the result synchronously, so
    it needs a status endpoint or a callback. NEXT: I add the job to the contract stage's surface
    list, route it to the build/implement stage, and the design locks the queue name up front.
    HIDDEN CATCH: this only stays cheap while the job is idempotent; a job that isn't safe to
    re-run will double-apply on a retry and needs a dedupe key."
```

## The 4-state actions, phrased this way (canonical set)

```
- label: "Approve as-is"
  description: "Keep the decision verbatim and run any gate for this section (e.g. the blast-radius
    ADR check). Approved is the baseline, so it gets no edits-log entry. Then move to the next decision."
- label: "Edit the wording"
  description: "You give the new wording / value in one go; I regenerate the decision under the new
    constraint and ask once more (one round, the second answer is final). I log the before/after for
    the critic."
- label: "Save as an open question"
  description: "I lift the decision out of its section and add a row to Open Questions with a
    Default-now value plus where-it-lands and a stage trigger (e.g. 'before /sup-build'). I ask for
    both next; if either is blank it downgrades to Drop with a warning. No gate, a defer is not an
    accepted decision."
- label: "Drop it"
  description: "I remove the decision. If it's a mandatory one I reframe the options and ask once
    more; a second drop escalates to Save-as-OQ with a suggested where-it-lands. If it's optional I
    leave it out, no replacement."
```

## Dry to explanatory (worked rewrite)

```
# TOO DRY (jargon-dense, no context, the failure to avoid):
Question: "Sync or async write for the record?"
Options:
  - label: "Sync"
    description: "Synchronous write."
  - label: "Async"
    description: "Asynchronous write."

# EXPLANATORY (context + why + glossed terms, do this):
Question:
  "How should this action persist its result, the moment it happens, or handed off to run in the
   background? Picture the user clicking Save: do we want the write to finish before the response
   returns, or accept the request and complete the write behind the scenes? This decides whether the
   user can rely on the result being durable when the call returns, and whether a failure surfaces to
   them or has to be reconciled later, which is the part that's easy to get wrong. Read both options
   below."
Options:
  - label: "Write synchronously (Recommended)"
    description: "Persist the record inline before returning the response (the caller waits for the
      write to commit). GAIN: when the call returns, the data is durable and any error is visible to
      the caller immediately, so it's trivially correct. LOSE: the caller blocks for the write, which
      eats into the latency budget on a slow store. NEXT: I note it in the contract stage's data
      surface and route it to the implement stage. HIDDEN CATCH: under a write spike the blocking call
      is where request latency backs up first, so this is wrong once the write path gets slow."
  - label: "Write asynchronously"
    description: "Accept the request and enqueue the write for a background worker (the response returns
      before the data is durable). GAIN: the request stays fast regardless of store latency. LOSE: you
      now own reconciliation, the caller can't assume the write landed, and a failed write must surface
      somewhere. NEXT: I add the queue + a status/retry decision to the design as a blast-radius ADR.
      HIDDEN CATCH: async writes can be observed out of order, so a read right after the write may miss
      it unless you add read-your-writes handling."
```

The dry version is unanswerable without already knowing the persistence model; the explanatory version teaches the term in the act of asking and makes the trade-off obvious.

## Why

The reader of these questions is the owner re-entering a feature cold three months later, or a junior opening the repo for the first time. Terse questions give neither the substance of the decision nor the difference between the options. This question technique is the heart of the interview engine: it is what makes the front half worth running. Preserve the glossing and trade-off framing verbatim; only the examples are project-specific.
