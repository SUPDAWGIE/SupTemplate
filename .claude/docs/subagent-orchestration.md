# Subagent orchestration

Read this when you actually delegate: a skill or session dispatching the Agent tool for one or more
units of work (`/sup-design-review`, `/sup-improve`, `/sup-autopilot`, any future orchestrator).
`CLAUDE.md` owns *whether* to delegate and which review needs independence; this doc owns *how*.

## 0. The delegation gate (decide before any pattern)

- **Work directly by default.** Delegate a substantial independent track that can run alongside
  useful local work, or a justified independent review. Do not delegate to avoid reading a small
  file, do not create an agent per phase, and do not enforce a reviewer count. A deterministic
  script beats an agent for a mechanical batch.
- **Wide delegates; deep does not.** *Wide* = many independent reads or edits, no unit needing
  another's result (a scope question across many documents is ideal fan-out). *Deep* = an iterative
  loop where each step depends on the last outcome; a subagent holds neither the shared state nor
  the reason the previous step answered as it did, so keep it local.
- **"I already know how to do this" is not "this is quick".** A self-contained, fully specified
  feature can still cost an order of magnitude more calls than expected; that is delegable work.
- Keep a run to about three concurrent subagents unless the owner asks for more. Prefer fewer, fuller
  units; size, review and tier per unit are in [`development-workflow.md`](./development-workflow.md) §5.

## 1. The brief

Give each unit its COMPLETE, self-contained spec up front (paths, not the parent conversation) and
let it run to completion instead of checking in:

- **Goal and context:** the outcome, the source paths to read (not your conclusions, see section 6),
  the constraints and invariants that decide correctness.
- **Exact outputs:** the files the unit may create or modify, by path. Everything else is read-only.
- **Evidence of completion:** what proves it done (files exist, named checks ran, their output
  quoted), and where its findings go.
- **Three clauses that pay for themselves:**
  1. An inherited number is a claim with its method: the delegate re-measures before building on it,
     and labels every claim it returns **measured** (by what), **inherited** (from where) or
     **inferred**.
  2. On a failed gate the delegate STOPS and reports the failure signature beside a like-for-like
     reference, rather than improvising around it.
  3. If an instruction would ship a worse defect or reopen a closed requirement, it stops and
     proposes the alternative.
- **Permitted surface:** name what the delegate may read, write and run. Do not infer tool
  permission from an agent's title.
- **No nested workflows.** An implementation delegate does not invoke the Skill or Agent tools: a
  nested workflow multiplies agents and can stop to wait for an owner the delegate cannot reach. It
  reads a skill file by path when it needs one.
- **Callers' tests.** A delegate that changes a module runs every test module that imports it, not only
  the suite named after it.
- **Return means finished.** It stops or hands over every background job before returning and names any
  that must keep running. Leftover wait loops otherwise run for hours.
- **Windows shell work** links [`windows-shell-traps.md`](./windows-shell-traps.md) in the brief.
- **Dictated requests** get one transcription-glossary line near the top of the brief mapping each
  speech-to-text artifact to the term it meant, so no delegate designs around a homonym. The
  owner's verbatim brief is never edited; the glossary sits beside it.

Send follow-ups only when requirements change, a dependency lands or a concrete blocker needs
resolving. Prefer completion notifications to status polling.

## 2. Disjoint exact outputs

- **Two units in one stage never write the same file.** Before launch, list each unit's output
  files and intersect them; an overlap means sequence them. Check the lists, do not eyeball
  independence: two "independent" units writing one file silently clobber each other's verified work.
- **Decide zones in the plan.** A zone is the directories or modules a unit owns. Waves fall out
  mechanically: `wave = 1 + max(wave of its blockers)`, then split each wave by zone; same zone
  means serialize. Re-check the intersection at launch, since a re-cut unit may have moved.
- **Scratch counts as output.** Give each parallel file-producing delegate its own scratch root and
  script names, and end with a controller check that every promised file really changed. Workers sharing
  one scratch tree silently revert each other.
- **A shared file two tracks need** gets one owner: either that track adds every change up front, or the
  other track's brief names the file and says to stop when it needs it.
- **Launch a wave in ONE message**, one Agent call per unit. Calls sent in separate messages run
  serially and throw away the planned parallelism without any visible symptom.
- **A wave is not a barrier.** When one unit returns, launch the next unit whose blockers are done,
  then process the result.
- **Shared stateful resources do not parallelize:** one live application or tool session, a build
  mutex, a single test environment. A plan whose units all need it is N waves of one; say so.

## 3. File handoff (brief in, findings out)

The controller's context is the scarce resource: pasting one brief into N prompts and letting N
full reports flood back burns it in proportion to fan-out width.

- **Brief once, pass the path.** Write the shared context to one file (`<scratch>/<slug>/brief.md`)
  and give each unit that path plus its mandate, pointing at the sections it needs. Workers still pay
  to read it; the gain is a stable source and a bounded controller.
- **Findings come back as compact text by default.** Hosts often refuse a findings file from a
  subagent, and read-only agent types have no write tool at all. Ask for an inline return sized to the
  finding; the controller saves it to `<scratch>/<slug>/<role>-findings.md`.
- **Ask for a file only from an agent that can write**, at a gitignored scratch path, for output too long
  to return: it writes the full findings there and returns a 3-line summary plus the path. Match the
  file's length to the substance, and copy the file rather than retyping a long return.
- **An implementation delegate returns a fixed contract**, inline, at most 25 lines, no code and no
  diffs: `STATUS` (`DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT`), `FILES`, `CHECKS` (command and
  result, with counts before and after), `REDPROOF` (each new test and why it failed before the code),
  `INTERFACES`, `CONCERNS`, `BLOCKERS`. A longer return is re-read on every later controller turn.
  `NEEDS_CONTEXT` is a defect of the brief; two in one run mean the units are cut too thin.
- **Never make a structured-output schema the only exit.** A unit whose findings exist nowhere else
  loses everything when the schema never validates. Keep schemas shallow; when a unit dies on
  schema retries, suspect the schema before the question.
- **A structured field is easier to parse, not more trustworthy.** Spot-check per-unit outputs, not
  only the synthesis; tell the synthesizer to flag degenerate inputs (a schema-valid stub). When a
  field and its own prose disagree, go to source. Treat a delegate's `file:line` as unverified until
  you re-resolve it.
- **Audits record the command behind every count**, so the next reader re-runs it instead of
  re-deriving it, and an audit refuses to generalize past what its sample can carry.
- **Where:** the session scratchpad for ephemeral runs; the task folder
  (`docs/tasks/<slug>/_review/`) when the findings are worth keeping or a ledger cites them. Scratch
  evidence evaporates with the session, so a scratch self-test proves the work happened but defends
  nothing; only a committed test does. The scratchpad is also inside the scope of any "this file
  does not exist" claim about agent output: look there before accusing a delegate.
- **A long-running driver gets a file mailbox** where mid-flight messaging is unavailable: it reads
  `<scratch>/<slug>/inbox.txt` between steps and logs each read, empty or not.

## 4. Durable ledger

Keep `progress.md` beside the brief. Write it BEFORE the first dispatch, listing every unit; mark a
unit DONE only after its findings are preserved (its file, or the controller's durable copy). After a
crash, `/clear` or compaction, re-read the ledger and re-dispatch only unfinished units whose
evidence is not still valid.

```markdown
# <slug> - ledger
brief: <scratch>/<slug>/brief.md   (written: yes)
- [x] software-architect -> architect-findings.md   DONE
- [ ] test-automation    -> (pending)
synthesis: (not started)
```

A reviewer that times out, fails, returns nothing or returns only a blocked marker did not review:
retry it once, then record it `NOT RUN` with the reason. Never count it as a reviewer with zero
findings, and never call a review clean while one of its reviewers is `NOT RUN`.

Optional for a one-shot fan-out; required for a run that outlives its context window. Clean up
scratch when the synthesis is delivered unless the findings were filed into the task folder.

A long-lived worker keeps its completed requirements, decisions, failed approaches and next action
in its task record at meaningful milestones. A successor gets the original scope, that record and
the actual file and runner state; no fixed tool-call ceilings or per-step handoff rewrites.

## 5. Evidence of completion and repair handoffs

- **DONE means evidenced.** The return names the files changed and the checks run with their
  result. The controller verifies the load-bearing part itself before building on it.
- **A repair handoff** carries the failed acceptance condition, the evidence and a reproduction.
  Repair an ordinary issue in the existing worker; use a fresh context for a demonstrably stuck
  approach, not after a fixed retry count. If a failing state must be handed on, name the failure
  and its reproduction so it is not mistaken for a new regression. Never claim DONE for incomplete
  work.
- **A correction is not done until every copy of the claim agrees.** Grep a distinctive phrase of
  the wrong statement across `wiki/`, `.claude/` and `docs/`, and fix it where it lives; a commit
  message is the one place nobody greps.
- **Collapse escalations by shape.** Before workers' "needs the owner" items reach the owner, group
  them by the DECISION being made, ask the general form once, and name instances only where the
  answer would differ.

## 6. Cold-read verification

An orchestrated run collapses author and verifier into one context, which is how a confident
falsehood survives.

- **Brief with document PATHS and the mandate, never with your conclusions.** A subagent told what
  you believe cannot refute it.
- **The verifier is not the producer** and is not handed the producer's reasoning: a verification
  dispatch gets the artifact and the claim.
- **Investigation shape:** readers, then one synthesis, then a verify pass over the synthesis that
  asks two questions: *is each load-bearing claim backed by a source, or an inference wearing a
  measurement's clothes?* and *is the mechanism what the claim says?* One qualified reviewer may
  cover both. Skip the verify pass and you have a confident synthesis of unchecked readers.
- **Required independent review or substantial delivery acceptance** goes to a clean-context
  reviewer with the actual artifacts and the question. Record unsupported claims and repair them.
  Do not launch another reviewer because a phase ended; add a lens only for an uncovered risk.

## 7. The orchestrator envelope (phase-gated autonomy)

Authorized phased execution (for example `/sup-autopilot`) uses the same delegation budget as
ordinary work: the mode controls approval cadence, not fan-out. Inside the approved scope, run each
phase through relevant verification and repair, update the task record at meaningful milestones and
commit by explicit pathspec when authorized. Approval rules stay in `CLAUDE.md`; do not invent a
second, stricter list here.

- **Narrate in plain words** at each real turn (a fan-out goes out, results return, a premise turns
  out false, you repair rather than accept, you are about to commit). A few sentences, not a status
  table or a question; long silence is worse than an interruption, and saying the thread aloud
  keeps it out of tool results that compaction will eat.
- **One event, one message.** Every controller call re-reads the controller's whole context, so what one
  event needs goes out together: the progress mark, the commit, the next launch and the line to the
  owner. Waiting for background work ends the turn, because its completion wakes the controller; never
  launch an agent only to wait for others.
- **The delegate is mortal, and that must be a non-event.** For a long program of like-shaped
  waves, each wave brief points at on-disk records, never at conversation; the test is whether a
  delegate that never saw the conversation can run it. Carry earlier waves' recorded results as a
  regression anchor each new wave must reproduce, and give each wave's record a slot for what it
  did NOT do and why, so a deferral is visible rather than indistinguishable from a miss.

## 8. Model selection by capability

Apply the capability policy in `CLAUDE.md`. Per unit, pick an available model and supported effort
for its ambiguity and risk: a lower-cost capable model for bounded implementation with clear
acceptance criteria; a stronger one for ambiguous decisions, hard diagnosis or high-risk review.
Record the choice and a one-line reason in the task record when one exists.

- Shared docs, skills and briefs name no concrete model IDs and no cross-provider equivalences;
  resolve them from the current host.
- Validate a cheaper executor on a bounded unit before widening its use, counting repair and review
  cost, not only its token price. A stronger model cannot repair a missing brief or an invalid
  measurement.
- `crew: light | standard | heavy` describes workload intent, not a model pin or an agent count.
- An agent file's `model:` frontmatter is Claude Code metadata; it does not configure other clients.

## 9. Capture useful feedback

Keep failure evidence and decisions in the task record. When tooling, workflow or verification
friction caused retries or needed a workaround, the controller files one short report in
`docs/feedback/` at completion or handoff, consolidating the workers' findings. Routine successful
steps need none.
