# Development Workflow, [PROJECT_NAME] (idea to shipped)

The single flow for taking an idea to shipped on this project. It is a **gated multi-phase
pipeline**: a question-heavy front (the interview / design / clarify engine) feeding a
test-first / gate / ship back, dialed by a size knob. Every stage below is an existing skill, a
specialist agent, or a lifecycle rule; this doc names the pipeline and the gates so you (and Claude)
follow the same path each time.

## Two orthogonal knobs

The owner's mental model is a pair of dials, and they are independent:

- **`size:` (XS / S / M / L)**, the **ceremony** dial (frontmatter on `design.md`). It governs how
  many phases run vs. collapse to a fast lane, how many `design.md` sections get real content, and
  whether ADRs are inline notes or full blocks. Bigger = more interview and a task map, NOT more
  paperwork. Owned by this doc.
- **interview depth (easy / medium / hard)**, the **question** dial. It governs how hard the
  interview probes: question volume, autonomy, which adversarial passes fire. Owned by
  [`interview-depth.md`](./interview-depth.md). Default medium; the owner wants MORE questions, so it
  is never suppressed except on trivial work.

`size` decides *how much ceremony runs*; `depth` decides *how hard the questions probe*. A large
feature can be designed at easy; a tiny one probed at hard.

## Five principles underneath it all

- **Question before design, design before build.** The interview engine (ask-style + socratic-loop +
  the clean-context `design-clarifier`) runs before a line of the design is written; the design doc
  exists before code. The design / improve / diagnose skills STOP for your approval before any
  implementation, on purpose.
- **Refuse if missing (the gating law).** Each phase reads the artifact the previous one wrote, and
  **hard-refuses when that artifact is missing, naming the skill that produces it**. A refusal is not
  an error: it's the pipeline telling you which step was skipped. `/clear` is mandatory on forward
  transitions, because the next phase re-reads its inputs from disk and needs no carryover.
- **The file is the memory.** Decisions live in `docs/` + the knowledge base, not the conversation
  (which compacts). Write as you go; hand off at every context boundary.
- **Verify, don't trust.** Build green, tests pass, and for anything with observable behavior a real
  run against the acceptance criterion, not a self-report. "saved: true" is not "it works." Anything
  a human must judge (visual polish, feel, ergonomics) is owner-deferred, never claimed.
- **Fold on ship.** Durable knowledge graduates into the knowledge base; the working folder is then
  archived. Nothing half-built lingers in the live set.

## The pipeline at a glance

```
            ┌─────────────── the question-heavy front ───────────────┐   ┌──── the gate/ship back ────┐
  IDEA ──▶ 0.READ ──▶ 1.INTERVIEW ──▶ 2.DESIGN ──▶ 3.CLARIFY ──▶ 4.CONTRACT ──▶ 5.TASK MAP ──▶ 6.IMPLEMENT ──▶ 7.REVIEW ──▶ 8.SHIP
            domain    /sup-spec       /sup-design-  /sup-design-  ## Contract    ## Task map     scaffold +     /sup-code-    fold +
            context   (router)        feature /     review        section of     (M+ only)       specialist     review        archive +
                                      /sup-improve   (clarify      design.md                      agent +                       roadmap
                                                      sweep)                                       /sup-build
            └─ refuse-if-missing gates: each phase names the skill that writes its input ─┘   └─ green gate ─┘   └─ ONE step ─┘
```

The never-skippable spine shrinks to **sup-design-feature -> implement -> sup-code-review -> sup-commit/ship**.
The interview, clarify, contract, task-map, and review stages collapse to a fast lane when their work
genuinely doesn't exist, dialed by `size:`. Gates are the point: you approve the design before build;
the build must be green before ship; ship folds-to-knowledge-base AND archives in one move.

## Entry points (intent -> where to start)

The front door is **`/sup-spec`**: a thin interview-and-route skill. It reads the relevant domain context
FIRST (read-context-then-interview), runs the depth-dial opening question, and ROUTES to the right
starting phase. It does not run the phases itself. You can also enter a phase directly:

| You want to... | Start with | Lands in |
|---|---|---|
| Not sure where this goes | `/sup-spec <one-line idea>` | routes you to one of the rows below |
| Build a brand-new (greenfield) feature | `/sup-design-feature <name>` | `docs/tasks/<name>/design.md` (`status: design`, `size:`) |
| Improve / extend / rework an EXISTING feature | `/sup-improve <feature + goal>` | `docs/tasks/<name>/design.md` (current-state + design + plan) |
| Fix a bug / explain weird behavior | `/sup-diagnose <behavior>` (plan-only) or land it via its `fix` front-half | a reviewed fix-plan + (if landing) a pinned RED test + a `_fixes/<date>.md` record |
| Record a decision you already made live | a `## Decision` block in the design (the blast-radius gate) | inline ADR in `design.md` |

If a request touches 3+ subsystems or needs many file reads, dispatch parallel research/explore
agents first; keep the main thread for decisions, not file dumps.

## The phases

Each phase names its precondition and the refusal it issues when that precondition is missing.

### 0. Read context (always)
- **What:** read the project's session-start context + the relevant domain/overview doc BEFORE designing. The knowledge base IS the architecture map; don't add a competing one, and reconcile-never-overwrite it.
- **Gate:** always runs. The best questions are context-grounded (an existing API contract, a stated budget, a duplicate module), so this precedes the interview.

### 1. Interview (`/sup-spec`, or the depth-front of the design skill)
- **What:** capture the one-line idea verbatim, then deep-dive in batches across the probing frames ([`ambiguity-checks.md`](./ambiguity-checks.md) Part 1). Writes no file.
- **Drives:** the depth dial as the single opening question; routes greenfield -> `/sup-design-feature`, rework -> `/sup-improve`, bug -> `/sup-diagnose`, trivial + invariant-clean -> a direct fast-path.
- **Size:** XS -> 3 to 4 questions + an assumptions ledger (batch-veto); M -> walk every decision.

### 2. Design (`/sup-design-feature` / `/sup-improve`)
- **What:** the spine. Produces `docs/tasks/<name>/design.md` (`status: design`, `size: XS|S|M|L`). Captures intent, user-facing behaviors, observable acceptance scenarios, the contract, risks, open questions. Coverage floor: every user-facing behavior carries >=1 acceptance criterion (depth-independent).
- **Refuses:** soft. Starts from a one-line ask; if no context, the first questions reconstruct the minimal spec inline.
- **Size:** XS -> inline note, may skip the clarify sweep; M -> full doc walked section by section.

### 3. Clarify (folded into `/sup-design-review`)
- **What:** the clean-context ambiguity sweep, the crown jewel for a solo dev (it breaks the author's blind spot). Dispatches `design-clarifier` (Mode A) over the design + the invariants; close-or-defer every ambiguity (zero dangling). `design-critic` runs the F1 to F6 coherence pass over the edits-log; F6 is the always-on-invariant linter.
- **Refuses:** **hard-refuse if `design.md` is missing** -> "run `/sup-design-feature <name>` first".
- **Size:** **skip if zero open questions** (offered at the handoff; XS/S fast-lane). Never auto-skipped.

### 4. Contract (a `## Contract` section of `design.md`)
- **What:** the interface surface the design implies, gathered into ONE section: new public function / API signatures, new config keys or flags, persisted-schema (DB table / serialized format) changes, and a **schema / data-migration version-bump plan** (staged in `docs/tasks/<name>/`, never a live migration at design time). Plus a runtime-flow diagram over the affected subsystems, confirmed in prose.
- **Derived-not-invented:** the surface is a function of the design's behaviors; generation that diverges is the bug this stage catches.
- **Refuses:** needs a design-complete `design.md`.
- **Size:** **skip if no contract change**; runs if a schema-version bump exists (the "XS-with-a-migration-still-runs" rule, gated hard on "does this touch persisted / serialized state?").

### 5. Task map (M+ only)
- **What:** a `## Task map` (a small dependency DAG + table) with per-task `layer` (a coarse subsystem tag for this project), `deps`, the design ACs it satisfies, a one-line DoD, and `files_hint`. The `layer` routes to the right agent.
- **Refuses:** needs a design-complete `design.md`.
- **Size:** XS/S -> a 2 to 4 line inline list, no DAG; M+ -> the DAG.

### 6. Implement (scaffold + specialist agent)
- **What:** SELECT a task -> delegate to the matching specialist (routed by `layer`) -> **build clean** (`[BUILD_COMMAND]`) -> run/verify the change -> `[TEST_COMMAND]` suite **only at milestones** (a green build suffices for most iterations). GATE = build green + the always-on invariants hold. **Sequential** where a shared resource (a single build, a live editor/server) makes parallelism unsafe. Logic tasks keep true RED-first; content/config/asset tasks use a spec-first verify variant (state the observe/diff target BEFORE the mutation, mutate, persist, re-observe + diff).

  | Layer | Specialist |
  |---|---|
  | architecture / cross-cutting | `software-architect` |
  | build / config / dependency failures | `build-debugger` |
  | tests | `test-automation` |
  | Claude Code infra (agents / skills / hooks) | `llm-ai-specialist` |

  (Add project-specific specialist agents and their layer routing here as the project grows.)

- **Refuses:** above XS, refuses without a `design.md` -> "run `/sup-design-feature <name>` first".

### 7. Review (`/sup-code-review`, two-stage)
- **What:** clean-context, read-only, a different agent than the implementer. Stage 1 = trace every design behavior to actual code + a test assertion (or an explicit owner-manual check); a behavior that never reached the diff is a stage-1 finding. Stage 2 = the always-on invariants + correctness / security / performance. Cite-or-drop, <= 7 findings.
- **Refuses:** needs an implemented change (non-empty diff).
- **Size:** always (non-skippable spine).

### 8. Ship (`/sup-commit` -> `/sup-pr` -> fold + archive)
- **What:** the lifecycle close, all in one move. **Two-tier verification:** Tier A (Claude-runnable: run the change, run `[TEST_COMMAND]`, run any perf/budget check, naming the AC + the observed result); Tier B (owner-only manual checklist for anything a human must judge) marked `owner-deferred` and **never claimed verified-working**. Then: fold durable knowledge into the knowledge base, flip `design.md status: shipped`, move the roadmap row Now -> Shipped, and `git mv docs/tasks/<name>/` to `docs/_archive/` (or `rm`). Commit trailers `Spec` / `AC` / `Fix` after the existing `Co-Authored-By`.
- **Refuses:** needs a PASS review (or a gate-green change).
- **Why one step:** the recurring failure mode is moving the index row but leaving the folder, so done work piles up. Fold + flip + archive is one action. Full rule: `.claude/rules/docs.md`.

### Off-spine: fix and decide
- **`/sup-diagnose` (the `fix` front-half):** spec-first, no depth dial. Reproduce -> triage (regression / design-bug / gap, with a marker) against `design.md` + past postmortems -> **RED pinning test** (a bug that can't be pinned STOPS the skill) -> minimal GREEN -> `_fixes/<date>.md` record -> grep BOTH `_fixes/` and the debug knowledge for recurrence. Keeps its plan-only mode as a fast-path.
- **`## Decision` (the inline ADR, blast-radius gate):** records a decision worth a doc. Worthiness = blast-radius 2-of-3: irreversible (>=3 days to redo) / multi-module contract / a legitimate non-strawman alternative. Fires 0 to 2 times for a typical feature, NOT 5 to 12. Writes an inline `## Decision: <imperative-title>` block (Drivers cite a stated budget / an invariant / a roadmap goal; >=2 considered options, no strawman; Chosen + why; Consequences with real negatives like "costs ~2ms/request" or "adds a migration requirement"). ADRs live inline per `CLAUDE.md`, never a `docs/adr/` tree; graduate to a knowledge-base ADR only for L-sized cross-domain decisions.

## The size dial (what each size runs vs inlines)

`skip` is always **skip-when-N/A**, never **skip-always**, and it is offered at the handoff for the
owner to pick, never auto-skipped. When `size:` is absent a phase defaults to M and says so loudly.

| Phase | XS | S | M | L |
|---|---|---|---|---|
| Interview | 3 to 4 Qs + ledger | walk real decisions | walk every decision | + full adversarial suite, raised effort |
| Design (`design.md`) | inline note, more `<!-- N/A -->` | sections 1 to 4, a sentence each | all 6 sections filled | M + a roadmap entry |
| Clarify sweep | skip if zero OQ | skip if zero OQ | run | run |
| Contract | skip if no surface change | skip if N/A (runs if a schema-version bump exists) | run | run |
| Task map | inline 2 to 4 line list | inline list | DAG | DAG |
| Implement | always | always | always | always, effort raised |
| Review | always | always | always | always |
| Ship | always | always | always | always |

The shortest legal route (XS, invariant-clean): `design-note -> sup-build -> sup-code-review -> sup-commit`.

## Cross-cutting discipline

- **Handoff at every context boundary.** Before a `/clear`, a new session, or a phase change, write a self-contained handoff doc + a one-line `>>>` START-HERE pointer inserted **below** the `<!-- /STATUS -->` marker of `production/session-state/active.md` (never inside the STATUS block — the statusline parses it and the trim keeps only the newest `>>>` line) + a paste-ready resume prompt. `/clear` is mandatory on a forward transition (the next phase re-reads from disk); NO `/clear` on a loop-back (review -> implement iterates).
- **docs/ vs knowledge base.** `docs/` = transient working output (specs, handoffs, reviews, fix-plans, findings), task-first, one folder per task, archived on completion. The knowledge base = durable knowledge about how the system works. Process/meta lives in `.claude/`. Full boundary: `.claude/rules/docs.md`.
- **Reading order before you touch a domain:** the session-start context -> the master index -> the relevant domain doc -> the page. Don't grep the knowledge base cold.
- **The roadmap is the index.** A single roadmap file (Now / Next / Later / Shipped). The design + ship skills keep it current (design promotes to Now; ship moves to Shipped).
- **Right-size.** Match effort to the task. Don't over-build a spec for a one-file change; don't ship a subsystem from a one-line plan.

## Fast paths (the size dial in practice)

- **A standard content item / small addition:** a scaffold (if the project has one) is the XS implement endpoint, brief -> approve -> build -> wire. No separate `design.md`; it carries its own structural DoD (build green + the domain invariant + a milestone test assertion).
- **A pure bug fix:** `/sup-diagnose` -> approve the fix-plan -> (optionally land it via the `fix` front-half) -> verify. The fix-plan folds into a debug knowledge-base page on completion.
- **A trivial mechanical edit:** just do it, then `/sup-build` + `/sup-commit`. No spec.

## See also

- `.claude/docs/ask-style.md` + `socratic-loop.md` + `interview-depth.md` + `ambiguity-checks.md`, the question engine the front half runs on.
- `.claude/agents/design-clarifier.md` + `design-critic.md`, the two clean-context adversaries.
- `.claude/rules/docs.md`, the docs / knowledge-base / archive lifecycle.
- `.claude/docs/context-management.md`, the file-is-memory + handoff discipline in depth.
- `.claude/docs/subagent-orchestration.md`, the file-handoff + ledger bar for any fan-out.
- `.claude/skills/README.md` + `.claude/agents/README.md`, the full catalogs.
