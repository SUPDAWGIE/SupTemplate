# Context management

Context is the most critical resource in a Claude Code session. Manage it actively.

---

## Core principle

**The file is the memory, not the conversation.**

Conversations are ephemeral — they get compacted or lost on crash. Files on disk persist. Write decisions to files immediately; don't rely on conversation history.

---

## Session state file

Maintain `production/session-state/active.md` as a living checkpoint. Update it after each significant milestone:

- Design decision made
- Implementation milestone reached (file created, function wired up)
- Test results obtained
- Build succeeded or failed

The file should contain a parseable STATUS block plus free-form working notes:

```markdown
<!-- STATUS -->
Feature: User Authentication
Task: Implement session token refresh
<!-- /STATUS -->

## Current Task

Implementing automatic session token refresh before expiry.

## Progress

- [x] Added `refresh_token` field to `Session` model
- [x] Wrote `refresh_if_near_expiry()` helper
- [ ] Wire into middleware
- [ ] Add tests

## Key Decisions

- Refresh threshold: 5 minutes before expiry (configurable via `AUTH_REFRESH_LEEWAY_SECONDS`)
- Refresh fails silently; caller retries with fresh login on 401

## Files Being Modified

- src/auth/session.ts
- src/auth/middleware.ts
- tests/auth/session.test.ts

## Next Steps

- Wire refresh into middleware
- Test expiry edge cases (clock drift, server-side revocation)
```

The STATUS block is parsed by the statusline for breadcrumb display.

After any disruption (compaction, crash, `/clear`), read the state file first.

---

## Incremental file writing

When creating multi-section documents (design docs, system docs):

1. Create the file immediately with a skeleton (all section headers, empty bodies)
2. Discuss and draft one section at a time in conversation
3. Write each section to the file as it's finalized
4. Update `active.md` after each section is written
5. Previous discussion about written sections can be safely compacted

This keeps the context window holding only the *current* section (~3-5k tokens) instead of the entire document's history (~30-50k tokens).

---

## Context budgets by task type

| Task type | Budget | Example |
|---|---|---|
| Light (read / review) | ~3k tokens startup | Code review, reading docs |
| Medium (single feature) | ~8k tokens | Implement one module, one endpoint |
| Heavy (multi-system) | ~15k tokens | Refactor a pipeline, new subsystem |

---

## Proactive compaction

- **Compact proactively** at ~60-70% context usage, not reactively at the limit
- **Use `/clear`** between unrelated tasks, or after 2+ failed correction attempts
- **Natural compaction points:** after writing a section to file, after committing, after completing a task, before switching topics
- **Focused compaction:** `/compact Focus on [current task] — sections 1-3 are written to file, working on section 4`

---

## Subagent delegation

Use subagents for research and exploration to keep the main session clean. Subagents run in their own context window and return only summaries:

- **Use subagents** when investigating across multiple files, exploring unfamiliar code, or doing research that would consume >5k tokens of file reads
- **Use direct reads** when you know exactly which 1-2 files to check
- Subagents do not inherit conversation history — provide full context in the prompt

---

## Recovery after compaction or crash

1. The `session-start.sh` hook detects and previews `active.md` automatically
2. Read the full state file for context
3. Read any partially-completed files listed in the state
4. Continue from the next incomplete task

---

## What survives compaction

The `pre-compact.sh` hook dumps into the conversation before compaction:

- Contents of `active.md`
- List of modified files (git diff)
- WIP markers in `wiki/features/`
- Recovery instructions

The compaction summary should preserve:

- Reference to `production/session-state/active.md`
- List of files modified and their purpose
- Architectural decisions and rationale
- Current task and which step you're on
- Unresolved blockers or questions

---

## General tips

- **Before editing code:** always have the relevant file(s) in context (read them first)
- **Before modifying a system:** read the system's design/overview doc if one exists
- **Build after changes:** run your build command and check the output — don't skip this
- **Feature docs:** check `wiki/features/<name>/design.md` (if you use the wiki workflow) for existing design before implementing
- **The wiki index:** `wiki/index.md` is the master catalog; `wiki/hot.md` (if using the plugin) is the session-start cache
