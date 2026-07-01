# Memory Index

> **This file is an EXAMPLE.** Your real memory lives in the user-scoped Claude directory (run
> `./scripts/memory-path.sh`), not in the repo. Copy this there as a starting point, then delete the
> example lines below.

> **One home per fact.** Each durable fact lives in exactly ONE place: a `.claude/rules/*.md` rule, a
> `wiki/` page, or one memory file. Memory entries that would duplicate a rule or wiki page are
> POINTERS (essence + path), not copies. Config counts and rosters live in `.claude/` — read the
> indices, never snapshot them here.
> **Consolidation cadence: quarterly** (merge duplicates, fix stale facts, prune the index).

<!-- Example entries — delete these and grow your own as you work. -->

- [Who the user is](example_user.md) — role, expertise, preferences (type: user).
- [Terse output preference](example_feedback_output.md) — how the user wants you to work + the why (type: feedback).
- [Current initiative](example_project_state.md) — ongoing work / goals / constraints not in the code (type: project).
- [Local tooling](example_reference_tooling.md) — pointer to an external tool, script, or dashboard (type: reference).
