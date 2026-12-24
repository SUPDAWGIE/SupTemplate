---
type: meta
status: shipped
created: 2026-12-24
updated: 2026-12-24
tags: [back-port, template, harvest]
---

# Template 2.4.0-alpha: harvest of the source project (2026-10-05 → 2026-12-24)

## Original brief (owner, 2026-12-24, translated from Ukrainian)

> We have our SupTemplate project, which we made from our project. A lot of time has passed and we
> had many changes, so please bring it up to date. Investigate and plan; when you have the full
> picture, update it and push it to GitHub. You can do everything in full autopilot mode.

Mode: `/sup-autopilot full`. Pushing to `origin/main` is authorized by the brief.

## Requirements

| ID | Requirement | Status |
|---|---|---|
| R1 | Generic improvements of the source project since 2026-10-05 land in the template | done |
| R2 | The template stays domain-neutral and safe to be public | done (scan of the whole diff) |
| R3 | A fresh `init` works and leaves no placeholder | done |
| R4 | CHANGELOG entry with a complete Files list, version bump | done (2.4.0-alpha) |
| R5 | Pushed to `origin/main` | see the commit |

## Assumptions (full mode)

- A1. Version `2.4.0-alpha`: new capabilities, no breaking removal.
- A2. The remote is public (its API answers 200 without a login). Private names and paths stay out of
  every new line. Six earlier local commits go out with this push unchanged; rewriting them was not
  asked for.
- A3. "No AI attribution" becomes the default because the owner decided it for all repositories.
- A4. The mods keep their Ukrainian on-screen text; the dashboard page is English, like the rest of the
  template.
- A5. Forward-porting this version into existing instances is separate work (`/sup-template-sync`).

## How it was done

Main session: process docs, policy, skills, agents, rules, Codex adapters, release. Three delegates, each
with its own scratch root: dashboard + vault search, mods, hooks + scripts. The hooks
were read line by line here; the scripts, the dashboard and the mods were scanned for side effects and
private data, and every test suite was re-run here before they landed.

## Checks

Measured on 2026-12-24, Windows, Git Bash:

- `scripts/tests`: 143 tests pass. `extras/run-dashboard/tests`: 134. `extras/ask-vault/tests`: 36 (fake
  embedder, no model).
- Mods: `claude plugin validate --strict` passes for all five; `claude plugin test`: 152 + 52 + 57 + 57 + 87,
  0 failures; the skill contract test passes.
- `bash -n` on every hook and script; mirrors in sync under both sync scripts; links resolve.

- Fresh `init.sh` in a scratch copy: exit 0, no placeholder left, mirrors in sync, session-start prints.
- Blind acceptance by a clean-context checker: ACCEPT WITH FIXES, no blockers. All its findings were fixed
  before the commit.

One delegate's test run was denied by the permission check (a wrapper script). Its files were then read
and the plain `unittest` command was run in the open here.

Not verified: the mods in a live session, the dashboard pages in a browser, macOS and Linux, bash 3.2.

## Settled

- No AI attribution by default. The dashboard page is English; the mods' screen text is Ukrainian.

## Not done

- Forward-port to existing instances (A5).

## Known bugs

- `validate-bash.sh` blocks a commit whose `-m` text quotes one of the blocked shapes; documented in
  `hooks-reference.md`.
