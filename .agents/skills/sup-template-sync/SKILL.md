---
name: sup-template-sync
description: "Use when the user wants to pull template updates into THIS project — forward-port from SupTemplate, sync from upstream, or upgrade to a newer template version, e.g. \"/sup-template-sync\", \"sync from the template\", \"forward-port the template changes\", \"bring us up to template 2.1.0\". Applies each CHANGELOG entry newer than this project's template-version.txt, semantically (preserving your placeholders and renamed prefixes). For the reverse direction (harvesting YOUR generic improvement back into the template) use the manual back-port ritual in docs/guide/back-port-from-upstream.md."
argument-hint: "[optional: target version, or TEMPLATE_PATH=... / UPSTREAM_URL=...]"
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent
---

When invoked as `/sup-template-sync [target-version]`:

Goal: forward-port template improvements into THIS already-customized project. You walk the
upstream `CHANGELOG.md` from this project's recorded `template-version.txt` to the target, and for
each entry apply its changes **semantically** — this project has substituted placeholders
(project name, build/test commands), possibly renamed the skill prefix, and attached its own
domain payload to the generic knobs, so you MERGE the behavioral change, you never byte-copy.

This is the automated companion to the manual ritual in
[`docs/guide/back-port-from-upstream.md`](../../../docs/guide/back-port-from-upstream.md). The
generic-vs-specific table in [`.claude/docs/template-backport.md`](../../docs/template-backport.md)
is the guardrail for what is even allowed to flow.

## Phase 0: Preconditions (guard, don't guess)

1. **No collision with uncommitted work.** Run `git status --short`. Unrelated dirty files (the
   owner's notes, another session's work) are fine: this skill commits by exact pathspec and never
   touches them. If a file the sync must change is itself dirty or untracked, stop and show it: the
   owner decides whether to commit it first or let the sync merge over it (back it up to
   `production/backups/` before any overwrite). Never stash.
2. **Confirm this is a template instance.** `template-version.txt` must exist at the repo root. If
   it's missing, this project wasn't initialized from SupTemplate; stop and say so.

## Phase 1: Read this project's stamp

```bash
cat template-version.txt        # e.g. 2.0.0-alpha — the version this project last synced to
```

That version is the floor: you apply every entry *strictly newer* than it.

## Phase 2: Locate the template source

Resolve where the upstream template lives, in this order:

1. **`TEMPLATE_PATH`** (env var or `$1` of the form `TEMPLATE_PATH=...`) — a path to a local clone.
   Default when unset: `D:\Development\Projects\SupTemplate` (the owner's local-clone convention).
   Use the clone's `CHANGELOG.md` and its actual files as the source of truth.
2. **`UPSTREAM_URL`** — a raw `CHANGELOG.md` URL (same convention as
   `scripts/check-template-updates.sh`). Use this only to READ the changelog + diff; to apply file
   changes you still need the file contents (fetch each raw file URL, or `git clone` the template to
   a temp dir and treat it as a local clone).

Prefer a local clone — you need the template's *file contents*, not just its changelog, to merge.
If neither resolves to a readable template, stop and report how to point at one (mirror the guidance
`check-template-updates.sh` prints).

Confirm the direction with the user before writing anything: "Sync this project from
`<TEMPLATE_PATH>` `<local-version>` → `<target-version>`?"

## Phase 3: Enumerate the delta (oldest-first)

```bash
# List upstream version headers newer than the local stamp. check-template-updates.sh already
# does this diff — reuse its conventions. Newest-first in the file; you process OLDEST-first.
grep -E '^## \[' "<template>/CHANGELOG.md"
```

- Take every `## [version]` entry **above** this project's stamp in the changelog (i.e. newer).
- If a `[target-version]` arg was given, stop at that version (don't apply anything past it).
- **Order matters: apply oldest → newest**, so later entries land on top of earlier ones exactly as
  they did upstream.
- If the delta is empty (`template-version.txt` already equals the newest upstream version), report
  "already up to date" and exit.

## Phase 4: Apply each entry, semantically

For each entry in the delta, oldest-first:

1. **Find the entry's `### Files` subsection.** Every entry from **2.1.0 on** MUST carry a `### Files`
   list naming every template file it touched, each bullet a backtick-quoted repo-relative path with
   a disposition (`new` / `modified` / `removed` / `renamed`).
2. **REFUSE-IF-MISSING.** If an entry in the delta has **no `### Files` list**, it predates this
   discipline (pre-2.1.0). Do NOT guess its file set. Stop, name the entry, and hand the user the
   manual fallback: forward-port that one entry by hand per
   [`docs/guide/back-port-from-upstream.md`](../../../docs/guide/back-port-from-upstream.md), then
   re-run this skill for the rest. (You may offer to process the entries you CAN, up to the gap.)
3. **Gate each file through the generic-vs-specific table** in `.claude/docs/template-backport.md`.
   If a listed file is in the "No / project-only" column (a domain specialist, a language/framework
   rule or validator hook, anything carrying domain payload), skip it and note why.
4. **Merge each remaining file by disposition:**
   - **`new`** — the file doesn't exist in this project: copy the template's version in, then
     re-apply this project's parameterization (substitute the placeholders this project resolved:
     project name etc.; rename the skill prefix if this project renamed `sup-`). Register it
     where the template does (e.g. a new skill → add its row to `.claude/skills/README.md`; a new
     hook that must be wired → add the `settings.json` entry).
   - **`modified`** — diff the merge source against this project's copy. The merge source is the
     template's **current** copy when syncing to the template's newest version (the usual case —
     the working tree already reflects the whole cumulative delta, so no per-entry historical
     checkout is needed). If a `[target-version]` cap was given and is OLDER than the template's
     newest version, the current tree contains future content you must NOT apply — read each file
     at the target release instead (`git -C <template> show <release-commit>:<path>`, resolving
     the commit from the release tag or the `chore(release)` commit for that CHANGELOG entry).
     Extract the *behavioral* change and re-apply it to this project's file,
     **preserving** this project's substituted placeholders, renamed prefix, and domain-payload knob
     values (its `NOISE_RE`, `TRACKED_EXTS`, `BUILD_COMMANDS`, critical-rules content, etc.). Take
     the generic version, keep the local payload — never clobber the payload with the template's
     no-op defaults.
   - **`removed`** — the template deleted this file. Consider removing this project's copy too
     (usually yes for infrastructure); confirm with the user if the file looks locally customized.
   - **`renamed`** — apply as a `git mv` mirror, preserving local parameterization in the new name.
   - For a large multi-file entry you MAY dispatch one `llm-ai-specialist` subagent per file to do
     the merge in parallel (give each the template file, this project's file, and the
     generic-vs-specific rule); otherwise merge inline.
5. **Syntax-check** any shell you touched: `bash -n <file>` for each modified `.sh`.

## Phase 5: Never touch instance-specific surfaces

Hard exclusions — these are the project's own, not the template's, no matter what a `### Files` list
says (a correct upstream entry never lists them, but guard anyway):

- Project skills / agents / rules that are **not** in the template (domain scaffolds).
- The **content** of `.claude/critical-rules.txt` (the file may exist in both, but its rules are the
  project's — only sync structural/format changes, never overwrite the project's actual rules).
- `wiki/` and `docs/` payload — durable project knowledge and working docs.
- `settings.local.json` (per-developer overrides) and `.mcp.json` (local MCP wiring).
- The project's resolved placeholder values everywhere.

## Phase 6: Stamp, report, commit

1. **Bump the stamp:** `echo "<target-version>" > template-version.txt` (the newest version you
   actually applied — record it even if you skipped project-only files, so the next run is relative
   to here).
2. **Report a file-by-file summary:** for each file — Applied (with a one-line what) / Skipped
   (project-only, with why) / Deferred (refuse-if-missing gap). Name any `settings.json` /
   `README.md` roster edits you made as side effects.
3. **Add a `CHANGELOG.md` entry to THIS project** under `## [unreleased]` recording the
   forward-port (what you took, what you deliberately skipped) — the pattern in
   `docs/guide/back-port-from-upstream.md` §5.
4. **Regenerate the agent mirrors** if any skill or agent changed and the project has
   `scripts/sync-agent-skills.sh`: run it, then `--check`. Mirror files go into the commit.
5. **Commit by exact pathspec on the commit — NEVER `git add -A`, never `git add … && git commit`**
   (the bare commit sweeps whatever a parallel session staged). New files need `git add -- <new>`
   first; then
   `git commit -F - -- <file1> <file2> … template-version.txt CHANGELOG.md` with the message
   `chore: forward-port from SupTemplate <target-version> — <summary>`, chained with
   `&& git show --stat HEAD`. Show the draft and the exact pathspec to the user before committing
   unless the run is pre-authorized (e.g. `/sup-autopilot full`).
6. Re-run the project's own tests / hooks (and `./scripts/find-placeholders.sh`) to confirm nothing
   regressed. Report the result. Do NOT push unless the user asks.

## Rules

- **Semantic, never byte-copy.** The instance is customized; a raw copy would wipe its placeholders,
  prefix, and domain payload. Always merge the behavioral change onto the local file.
- **Files: list is the contract.** You walk exactly the entry's `### Files` list — no more (don't go
  spelunking for changes it didn't declare), no less. A missing list is a hard stop, not a guess.
- **Guardrail table wins.** `.claude/docs/template-backport.md` decides what may flow; when in doubt,
  skip and tell the user.
- **Pathspec commits only.** Never `git add -A` / `git add .`, and the pathspec goes on the
  `git commit` itself — an instance's working tree and index have local churn this skill must not
  sweep in.
- **One direction.** This skill only forward-ports (template → project). Harvesting a generic
  improvement the other way (project → template) is the manual ritual in
  `docs/guide/back-port-from-upstream.md`.
