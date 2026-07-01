# Skill Authoring Standard — [PROJECT_NAME]

How to write and edit `.claude/skills/*/SKILL.md`. Two load-bearing rules, then a checklist.
The `llm-ai-specialist` agent and any skill-authoring flow read this first.

## Rule 1 — `description:` is a TRIGGER, never a workflow summary

The frontmatter `description:` is a ROUTER. Its only job is to answer "should the model OPEN
this skill right now?" It is read into context for every session as part of skill discovery;
the body is loaded only after the skill is invoked.

**The failure mode (evidence-backed):** if the description summarizes the skill's PROCESS, the
model follows the *description's* abbreviated process and skips the body. A known canonical case:
a description that said "review between tasks" made the agent run ONE review when the body said
TWO. An abbreviated step list in the description silently overrides the full one in the body.

**The rule:**
- Write the description as a trigger: **`Use when <the situations / user phrasings that should
  invoke this>. <at most one clause naming what it produces>.`**
- Put EVERY process detail — steps, phases, gate counts, agent counts, tool chains, "stops
  before X", loop names like P0->P9 — in the BODY only. The description must never be the sole
  home of a process step.
- Keep concrete trigger phrasings the owner actually says ("re-skin <thing>", "prep for
  /clear") — those are triggers, not process, and they make routing accurate.
- Name sibling skills only to DISAMBIGUATE routing ("for bugs use /sup-diagnose; for greenfield
  use /sup-design-feature"). That is a trigger aid, not a workflow summary.

**The test:** read ONLY the description. If a model could (and would be tempted to) *perform the
task* from it, it leaks process — tighten it. A good description makes the model OPEN the skill;
the body then drives the work.

```
# LEAK (narrates process; model may do the abbreviated version and skip the body)
description: "Investigates code + docs, writes a fix-design doc, runs a subagent review, folds
findings back, stops before implementation."

# TRIGGER (routes; the body owns the process)
description: "Use when the user wants an existing bug or suspicious behavior investigated and a
reviewed fix-plan written (not implemented). For greenfield use /sup-design-feature."
```

## Rule 2 — author skills test-first (writing-skills-as-TDD)

Treat a skill (or a skill edit) like code under test: a skill is a rule that must survive
pressure, so prove it does.

Before writing or strengthening a skill:
1. **Baseline.** Dispatch a subagent against a realistic pressure scenario the skill is meant to
   govern, WITHOUT the skill (or with the current version). Capture the exact rationalizations /
   shortcuts it takes ("the description already says to review, so one pass is enough").
2. **Close the loopholes.** Write or strengthen the skill so those specific rationalizations no
   longer have room. Phrase rules to defeat the actual excuse, not a generic one.
3. **Re-test.** Re-run the scenario with the new skill; confirm the rationalization no longer
   survives. If it does, the wording is too weak — iterate.

**Applied to Rule-1 description edits (the lightweight TDD check):** before removing process
prose from a description, confirm the BODY already contains every step you are removing. The
test passes when the body is the complete process and the description is a pure trigger; it
fails (and you must add the step to the body first) if the description was the only place a step
lived.

## Checklist (every new or edited skill)

- [ ] `description:` is a trigger ("Use when ..."), not a process synopsis (Rule 1).
- [ ] Every process step / count / gate lives in the BODY, not only the description.
- [ ] Concrete invocation phrasings the owner says are in the trigger.
- [ ] Sibling-skill mentions are for disambiguation only.
- [ ] `allowed-tools:` lists only what the skill needs (over-permissioning is a smell).
- [ ] `name:` matches the folder name.
- [ ] For a substantive new rule: the test-first loop (Rule 2) was run, not skipped.
- [ ] `.claude/skills/README.md` updated if the skill set changed.
