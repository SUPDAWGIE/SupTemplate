# Interview depth, easy / medium / hard (the question dial)

> **Reference-only.** Not a skill. The Q&A skills (`/sup-spec`, `/sup-design-feature`, `/sup-improve`,
> `/sup-diagnose`, `/sup-design-review`) read this for the canonical three levels and how each adapts.
> The dial tunes **how much the skill decides on its own vs. interrogates you**: question volume,
> autonomy, and which adversarial passes run. It does **not** tune *completeness*: every acceptance
> criterion is still covered, and the always-on invariant checklist still holds, at every level (the
> coverage floor below).

## Two orthogonal knobs

There are **two** dials, and they are not the same:

- **`size:` (XS / S / M / L)** = the **ceremony** dial. It governs how many `design.md` sections get real content vs. a one-liner, whether the contract / review / task-map stages run, and whether ADRs are inline notes or full blocks. Lives in `design.md` frontmatter. Owned by the workflow doc.
- **interview depth (easy / medium / hard)** = the **question** dial. It governs how hard the interview probes: question volume, autonomy, and which adversarial passes (design-clarifier, software-architect) fire. Owned by this file.

They compound but they are independent: a large feature can be designed at `easy` (decide the obvious calls, surface a ledger) and a small one can be probed `hard` (interrogate every edge). The owner's mental model is exactly this pair.

## The inverted default (owner preference)

The upstream methodology defaulted the dial **down** for a team (terser, fewer questions). This template **inverts** it: the owner WANTS more questions, that is the part of the methodology worth keeping. So:

- Default to **medium** (walk the real decisions), not easy.
- Drop to terser-than-medium **only on genuinely trivial work** (a one-value tweak, a mechanical rename).
- **Never suppress the engine.** Even at easy, the skill states its assumptions and lets the owner veto. A non-interactive / background run (e.g. a batch job) may self-decide reversible calls and defer the interview, but that is the only place the questions go quiet.

## How the level is chosen (every consuming skill, step 1)

A consuming skill resolves the level once, at the top of its run, highest precedence wins:

1. **A `--depth=easy|medium|hard` argument** on the invocation, if present: silent, no question.
2. **The opening `AskUserQuestion`**: ONE depth-selection question, phrased per [`ask-style.md`](./ask-style.md) (explanatory, every term glossed). Its **default option** (the "(Recommended)" first one) is **medium**. The owner can always override per run.

The opening question states what the level will *do* to this run ("easy: I decide the reversible calls myself and list my assumptions for you to veto; hard: I walk every decision and run the failure-mode + architecture passes"), so the owner picks with eyes open. This opening question doubles as the `size:` question when the skill needs both (one combined AskUserQuestion: ceremony size + probe depth), since the owner treats them as one ceremony instinct.

## What each level governs

| Axis | **easy** | **medium** (default) | **hard** |
|---|---|---|---|
| **Question volume + autonomy** | Skill decides the reversible / low-stakes calls itself with project defaults (which base class/module, default config values, file location); asks ONLY the irreversible / high-blast-radius ones (persisted schema, public API signatures, data-migration shape). **States every assumption it made** in a ledger so the owner can veto. | The balanced Socratic walk, one `AskUserQuestion` per real decision. | Walks **every** decision; each question **foregrounds the trade-off** (gain / lose / hidden catch); probes edges adversarially. |
| **Ideation / adversarial passes** | Skip the suite, deep-dive answers only. | `design-clarifier` failure-mode pass (Mode B) + a light scan of the relevant domain docs for adjacent prior work. | Full suite: `design-clarifier` (Mode B) + `software-architect` (a multi-lens trade-off matrix, e.g. correctness / performance / maintainability). |
| **Edge-case probing** | Only edges that change the blast radius (or the budget). | The design's stated failure / edge criteria. | Adversarial: hunt for unstated edges, push on every "what if", run the full `design-clarifier` pass. |

Read the axes together: **easy** is "trust the defaults, show me what you assumed"; **medium** is "walk the real decisions with me"; **hard** is "interrogate me, run everything, leave nothing un-probed". The dial scales *effort spent asking*, not *effort spent being correct*.

## The assumptions ledger (easy only)

At `easy`, every decision the skill made **for** the owner (instead of asking) is recorded as a one-line ledger entry and surfaced together before the write-point:

```
- Assumed: <decision> = <chosen value>  because <default rationale>.  [veto?]
```

The owner gets ONE `AskUserQuestion` to veto / adjust the ledger as a batch (or accept all). A vetoed assumption becomes a real medium-style question for that one item. This is the easy-level safety net: autonomy without silent commitment, the owner sees every default before it's locked, just not as N separate prompts. (At medium/hard there is no ledger, those levels asked directly.)

## The coverage floor is depth-independent (correctness, not a preference)

Depth tunes **how many questions** and **how much autonomy**, never **what gets covered**. These hold at **every** level:

- Every user-facing behavior carries >=1 acceptance criterion (the **coverage floor**), and the floor keeps the coverage types where they apply: happy / failure-edge / performance-budget / invariant / schema-versioning.
- The **always-on invariants checklist** is covered regardless of depth. Even at easy, a design that touches a persisted schema, a public API, or a security boundary must still respect the project's always-on rules (see `CLAUDE.md`'s invariants + the path-scoped `.claude/rules/*.md`).

`easy` reaches the floor by **deciding** the "how" with defaults and listing them in the ledger; `hard` reaches it by **asking**. The destination is identical. A skill must never drop an AC, a coverage type, or an invariant check because the level is `easy`: that's a correctness bug, not a depth choice. If easy can't infer the "how" for a coverage-relevant decision, that decision is one of the irreversible / un-inferable ones it **must** ask about regardless of level.

## Per-skill adaptation (the delta each consuming skill applies)

- **`/sup-spec`**: the dial is the opening question and routes nothing about depth downstream except by passing `--depth=` into the skill it routes to.
- **`/sup-design-feature` / `/sup-improve`**: the level gates the per-section Socratic question volume and which ideation / adversarial passes fire (table above). The coverage floor and the invariant checklist are floors, enforced at every level.
- **`/sup-design-review`**: the level gates how aggressively the `design-clarifier` ambiguity sweep and the reviewer fan-out probe (easy: only build-divergence that changes behavior; hard: adversarial, every fork surfaced). Every surfaced ambiguity is still Resolved or Deferred at every level, none dangling.
- **`/sup-diagnose`**: no depth dial in the fix path (a bug has one correct cause); it runs spec-first regardless. The dial applies only if it falls back to a design-style rework.

A consuming skill adds a one-line pointer to this file at its depth-selection step and reads the level as a parameter into its existing loop; it does not re-implement the dial.
