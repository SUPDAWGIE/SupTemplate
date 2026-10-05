---
description: Where scripts, tools, working-docs, and temp files live for [PROJECT_NAME] - applies when adding or moving files under Scripts/, Tools/, or docs/
paths: ["Scripts/**", "Tools/**", "docs/**"]
---
# Repo layout: Scripts/ vs Tools/ vs docs/ vs wiki/ vs temp

The folders below drift into overlap over time. This is the rule that decides where a new file goes.

## The boundary

| Folder | Holds | Test |
|---|---|---|
| `Tools/` | **Durable, reusable, capability-named** tooling owned by a skill or a wiki pipeline doc | "Will this be re-run as a named capability?" |
| `Scripts/` | **Task scripts**: the drivers a skill invokes, plus active utility scripts | "Is this wired into a skill or a live workflow?" |
| `Scripts/_archive/`, `Tools/_archive/` | **Retired one-offs**: finished, unreferenced scripts kept for reference | "Done, nothing references it, but might want to read it later" |
| `docs/` | **Working-docs, task-first**: ONE folder per task under `docs/tasks/<name>/`, for every kind of work (a feature task is anchored by a `design.md`, anything else by a `README.md`; feature-vs-not is the anchor's `type:`, not a folder). A standing initiative-less policy lives where it is enforced (`.claude/rules/` / `CLAUDE.md` / `wiki/`). Committed, travels with the repo. | "Session working output that should be version-controlled but is NOT durable system knowledge" |
| `wiki/` | **Durable project DB only**: system docs, domain knowledge, concepts (NOT feature design docs; those live in `docs/tasks/`) | "Is this evergreen knowledge about how the project works?" |
| gitignored temp (e.g. a scratchpad or `production/`) | **Throwaway** intermediates | "Do I ever need this after this session?" (No -> temp) |

## Rules

- A NEW script that a skill or workflow calls goes in `Scripts/`. A NEW durable, named capability (with its own subdir or a skill that owns it) goes in `Tools/`.
- When a script is finished and referenced by nothing (`.claude/`, `wiki/`, hooks, config), move it to the sibling `_archive/` (reversible) rather than leaving it to read as live. Deleting is also fine; git history preserves it. Do not let one-offs accumulate at the root.
- Working-docs (handoff / decision / findings / plan / audit) are created under `docs/`, NOT `wiki/`, and route into their TASK folder `docs/tasks/<name>/` (one folder per task, feature or not), not a type folder. A closed task/program folder `git mv`s to `docs/_archive/tasks/` once its durable content is folded to `wiki/` (or `.claude/`), never left to linger in the live set. `wiki/` stays the durable knowledge base.
- **Match a working-doc's length to what the task needs.** A handoff, review, plan, findings or audit
  doc covers the substance and stops: no padded preamble, no background the reader already has, no
  summary section that restates the body, no template section left in because the template had it.
  Citation and claim-provenance rules (symbol over `path:line`, measured / inherited / inferred) live
  in `.claude/rules/docs.md`.
- Never commit language build artifacts (e.g. `__pycache__/`, `*.pyc`, `node_modules/`, `dist/`, `target/`) or regenerable run-output (result/log JSON); these are gitignored. Real pipeline outputs route to a gitignored output dir (e.g. `production/`).
