# Interview depth: easy / medium / hard

Use this when a design task has material unresolved product choices or the owner asks to be
interviewed. Depth controls how far to explore, not correctness, approval permissions or a number of
agents. `CLAUDE.md` owns execution policy; `/sup-autopilot` controls approval cadence.

## Choosing the level

Honor an explicit `--depth easy|medium|hard` (or `--depth=...`) or a natural-language preference.
Otherwise use **medium** for real product decisions and a lighter approach for a clear small task.
Do not ask the owner to pick a depth unless the preference materially changes the work and cannot be
inferred.

| Depth | Approach |
|---|---|
| easy | Make reversible, evidence-grounded choices; surface material assumptions; ask only for decisions that cannot safely be inferred |
| medium | Discuss the real unresolved product trade-offs; combine related choices where useful |
| hard | Explore alternative approaches, failure cases and hidden assumptions in depth; select independent review for the actual risks |

Depth is independent of `size:` (the ceremony a design needs, inferred from dependencies and risk).
A large feature can be designed at easy; a small risky one can be probed hard.

## What no level changes

- **No question quota and no reviewer panel.** Independent review follows the risk boundaries in
  `CLAUDE.md` (persisted state, concurrency, cross-system contracts, program-sized designs, explicit
  deep review), at every depth.
- **Approval boundaries hold.** Full autopilot records assumptions within the authorized scope
  rather than opening a routine interview or a batch-veto gate. Semi keeps one design approval;
  prior approval is not replayed. A plan-only request still stops at the proposal.
- **Coverage holds.** Every required behavior still needs suitable acceptance evidence: the happy
  path and relevant failure edges, stated budgets, invariants and persisted-data compatibility. The
  always-on rules in `CLAUDE.md` and `.claude/rules/` apply at every depth; lighter interviewing
  never weakens them. A genuinely unresolved required decision gets its consequence named and is
  resolved before dependent implementation.

## Assumptions

At easy (and in full autopilot) record the material choices made for the owner as a short list in
the task record: `Assumed: <decision> = <value>, because <evidence>`. Present it for correction;
do not turn every reversible default into a new approval.

## Per-skill use

- `/sup-spec` passes known depth and scope onward without reopening them.
- `/sup-design-feature` and `/sup-improve` use depth for product exploration; for an explicit
  section-by-section interview they use [`socratic-loop.md`](./socratic-loop.md), otherwise
  [`ask-style.md`](./ask-style.md) and ask only what changes the result.
- `/sup-design-review` uses depth for breadth of probing.
- `/sup-diagnose`: a defect investigation needs evidence and a reproduction, not a design interview.
