# Changelog

All notable changes to this template are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **`### Files` discipline (from 2.1.0 on):** every entry MUST name every template file it touched in
> a `### Files` subsection — that list is the contract `/sup-template-sync` walks to forward-port the
> entry into a live project. Entries before 2.1.0 predate the discipline. See
> [`.claude/docs/template-backport.md`](.claude/docs/template-backport.md).

---

## [2.4.1-alpha] — 2026-12-24

### Fixed

- **The status line now loads.** `settings.json` used the key `statusline`; Claude Code reads
  `statusLine`, so the shipped script never ran.
- **README** describes the template as it is today: built for Claude Code, readable by Codex and other
  `AGENTS.md` tools, with what works where. The old text called it Claude-only. The quick start removes the
  template's own remote, and the update section names `/sup-template-sync`.
- `START_HERE.md` no longer lists the `terse` output style as disabled; it is on by default.

### Added

- `LICENSE` file with the MIT text the README already named.

### Files

- `.claude/settings.json` — modified (rename the key `statusline` to `statusLine`)
- `README.md` — modified (template-only)
- `START_HERE.md` — modified (template-only)
- `LICENSE` — new (template-only)
- `docs/guide/back-port-from-upstream.md` — modified (template guide; not forward-ported)

---

## [2.4.0-alpha] — 2026-12-24

Harvest of the source project's `.claude/` evolution from 2026-10-05 to 2026-12-24. The themes: a fresh
reader checks every design before it is approved, reviews go where they pay, a check must be able to
fail, and long runs show themselves and hand off early.

### Added

- **`design-paraphraser` agent** and the paraphrase check: a clean-context reader restates every written
  `design.md` before approval; a gap between its paraphrase and the brief is a finding.
- **`frame-describer` agent** (optional): a blind describer of screenshots for visual claims.
- **`/sup-autopilot review=deep`**: design review in rounds until two clean rounds in a row, three at most.
- **Claude Code mods extra** (`extras/claude-mods.md`): `sup-handoff` (offers a handoff at a context
  threshold and carries the work into a fresh context), `sup-run-progress`, `sup-decide`, `sup-backlog`,
  `sup-gauge`. Their on-screen text is Ukrainian; the READMEs name the files that hold it.
- **Helper scripts with unit tests:** `agent_rules.py` (which scoped rules apply to a path),
  `skill_shape_check.py` (length, contents-list and reference rules for skills), `git_index_lock.py`
  (moves a provably stale `index.lock` aside), `measure_run.py` (token use of a session by role).
- **`.claude/docs/windows-shell-traps.md`**: Git Bash and PowerShell 5.1 traps that fail quietly.
- **`bat-crlf.sh` hook**: gives a `.bat` / `.cmd` written by an agent the CRLF endings cmd.exe needs.
- **`wiki/ideas.md`, `wiki/known-issues.md`**: parking lists for "good, but not now".
- **`.gitattributes`**: LF for `.sh`, `.py` and `.toml`, CRLF for batch files, so a Windows clone with
  `core.autocrlf=true` no longer breaks the hooks.

### Changed

- **No AI attribution by default** in commits and pull requests: `attribution` in `settings.json`,
  `rules/commits.md`, `sup-commit`, `sup-pr`. A project that wants it deletes the block and says so.
- **`CLAUDE.md` / `AGENTS.md`**: a suggested cause is a hypothesis; a failed approach is changed, not
  repeated; a broken control is inconclusive. `AGENTS.md` gains a routing table.
- **`development-workflow.md`**: questions in rounds, findings sorted as fix / contest / escalate /
  decline, settled and churn rules, three-step contract migration, unit size and capability tier, point
  review for foundation and risky units plus one final review, two re-reviews at most, and Settled / Not
  done / Known bugs lists at delivery.
- **`subagent-orchestration.md`**: findings come back as text by default, a fixed return contract for
  implementation delegates, separate scratch roots, `NOT RUN` for a reviewer with no result.
- **Skills:** `sup-diagnose` rewritten around evidence and controls (about half the length);
  `sup-autopilot`, `sup-design-review`, `sup-design-feature`, `sup-improve`, `sup-code-review`,
  `sup-spec`, `sup-test`, `sup-commit`, `sup-pr`, `sup-handoff` and `sup-template-sync` updated to match.
- **Rules:** `tests.md` (red control for every driver, one quarantine list with expiry dates, test hooks
  behind a seam), `code-standards.md` (file size, temporary switches), `docs.md` (reader first).
- **Hooks:** `session-stop.sh` and `pre-compact.sh` read git without taking `index.lock`;
  `validate-bash.sh` also covers the PowerShell tool, blocks three Windows shapes that run nothing or
  damage a commit message, and sends its warnings to the model as well as the user.
- **`settings.json` sets `PYTHONUTF8=1`**, so Python prints non-Latin text on Windows.
- **`init.sh`** rewrites only files that hold a placeholder (54 s instead of over two minutes on the
  Windows PC it was measured on).
- **Closed work records** of earlier template releases moved to `docs/_archive/tasks/`, so a fresh project
  no longer starts with them in its in-flight count.
- **`settings.json` deny list**: force-push with the flag or a `+refspec` anywhere in the command, and
  every forced `git clean`, for Bash and PowerShell. `--force-with-lease` is denied too.
- **`.codex/agents/*.toml`** are thin adapters that point at the shared role file instead of copying it.
- **Run dashboard:** per-skill flows (`init --flow improve|diagnose|feature|review`), `--what` / `--did`
  / `--checked`, a journal, `ask` / `answered` with a paused clock, `check`, plain-word pages.
- **Ask vault:** a page that is not UTF-8 is skipped by name instead of stopping the update; the
  off-domain gate counts a single-page word beside a never-seen one.

### Not ported (stays in the source project)

Engine and editor tooling, the work-claims registry (still engine-coupled), art, narrative, publishing
and playtest skills, the shared media repository layout with its `production/_local/` state path, and the
checks behind three of the ported rules (file-size baseline, test quarantine, red-control list) plus the
check selector and the release gate: they are written against that project's runners and source layout, so
a project builds its own. Also the
`sup-ship`, `sup-workspace`, `sup-lens` and `sup-quest-loop` mods (tied to those tools).

### Files

- `.claude/agents/README.md` — modified
- `.claude/agents/_index.md` — modified
- `.claude/agents/design-paraphraser.md` — new
- `.claude/agents/optional/frame-describer.md` — new
- `.claude/docs/README.md` — modified
- `.claude/docs/ask-style.md` — modified
- `.claude/docs/context-management.md` — modified
- `.claude/docs/development-workflow.md` — modified
- `.claude/docs/hooks-reference.md` — modified
- `.claude/docs/skill-authoring.md` — modified
- `.claude/docs/subagent-orchestration.md` — modified
- `.claude/docs/template-backport.md` — modified
- `.claude/docs/windows-shell-traps.md` — new
- `.claude/hooks/bat-crlf.sh` — new
- `.claude/hooks/optional/validate-bash.sh` — modified
- `.claude/hooks/pre-compact.sh` — modified
- `.claude/hooks/session-stop.sh` — modified
- `.claude/hooks/validate-bash.sh` — modified
- `.claude/rules/code-standards.md` — modified
- `.claude/rules/commits.md` — modified
- `.claude/rules/docs.md` — modified
- `.claude/rules/tests.md` — modified
- `.claude/settings.json` — modified (on forward-port add the missing deny entries, the two hook lines, `env.PYTHONUTF8` and `attribution`; keep the project's own)
- `.claude/skills/README.md` — modified
- `.claude/skills/optional/sup-hook-check/SKILL.md` — modified
- `.claude/skills/sup-autopilot/SKILL.md` — modified
- `.claude/skills/sup-code-review/SKILL.md` — modified
- `.claude/skills/sup-commit/SKILL.md` — modified
- `.claude/skills/sup-design-feature/SKILL.md` — modified
- `.claude/skills/sup-design-review/SKILL.md` — modified
- `.claude/skills/sup-diagnose/SKILL.md` — modified
- `.claude/skills/sup-handoff/SKILL.md` — modified
- `.claude/skills/sup-improve/SKILL.md` — modified
- `.claude/skills/sup-pr/SKILL.md` — modified
- `.claude/skills/sup-spec/SKILL.md` — modified
- `.claude/skills/sup-template-sync/SKILL.md` — modified
- `.claude/skills/sup-test/SKILL.md` — modified
- `.codex/README.md` — modified
- `.gitattributes` — new (merge its lines into an existing file)
- `AGENTS.md` — modified (policy sections only; keep the project's own content)
- `CLAUDE.md` — modified (policy sections only; keep the project's own content)
- `README.md` — modified (template-only)
- `START_HERE.md` — modified (template-only)
- `docs/guide/customizing-agents.md` — modified (template guide; not forward-ported)
- `docs/guide/customizing-skills.md` — modified (template guide; not forward-ported)
- `docs/guide/getting-started.md` — modified (template guide; not forward-ported)
- `extras/README.md` — modified
- `extras/ask-vault.md` — modified (only where the extra is installed)
- `extras/ask-vault/README.md` — modified (only where the extra is installed)
- `extras/ask-vault/corpus.py` — modified (only where the extra is installed)
- `extras/ask-vault/eval.py` — modified (only where the extra is installed)
- `extras/ask-vault/params.py` — modified (only where the extra is installed)
- `extras/ask-vault/search.py` — modified (only where the extra is installed)
- `extras/ask-vault/store.py` — modified (only where the extra is installed)
- `extras/ask-vault/tests/test_ask_vault.py` — modified (only where the extra is installed)
- `extras/claude-mods.md` — new (only where the extra is installed)
- `extras/run-dashboard.md` — modified (only where the extra is installed)
- `extras/run-dashboard/README.md` — modified (only where the extra is installed)
- `extras/run-dashboard/dashboard.html` — modified (only where the extra is installed)
- `extras/run-dashboard/flows.json` — new (only where the extra is installed)
- `extras/run-dashboard/index.html` — modified (only where the extra is installed)
- `extras/run-dashboard/run_state.py` — modified (only where the extra is installed)
- `extras/run-dashboard/tests/test_run_dashboard.py` — modified (only where the extra is installed)
- `init.ps1` — modified (template-only)
- `init.sh` — modified (template-only)
- `scripts/agent_rules.py` — new
- `scripts/bat_crlf_hook.py` — new
- `scripts/enable-extra.sh` — modified
- `scripts/git_index_lock.py` — new
- `scripts/measure_run.py` — new
- `scripts/skill_shape_check.py` — new
- `scripts/sync-agent-skills.ps1` — modified
- `scripts/sync-agent-skills.sh` — modified
- `scripts/tests/test_agent_rules.py` — new
- `scripts/tests/test_bat_crlf_hook.py` — new
- `scripts/tests/test_git_index_lock.py` — new
- `scripts/tests/test_measure_run.py` — new
- `scripts/tests/test_skill_shape_check.py` — new
- `scripts/tests/test_validate_bash_hook.py` — new
- `wiki/README.md` — modified
- `wiki/ideas.md` — new (skip when the project already keeps such a list)
- `wiki/index.md` — modified
- `wiki/known-issues.md` — new (skip when the project already keeps such a list)
- `extras/claude-mods/**` — new (opt-in extra)
- `.codex/agents/*.toml` — regenerated by `scripts/sync-agent-skills.sh` (now thin adapters)
- `.agents/skills/**` — regenerated mirror
- `docs/_archive/tasks/{ask-vault-extra,v2.3-harvest}/README.md` — moved from `docs/tasks/` (template-local, not forward-ported)
- `docs/_archive/tasks/v2.4-harvest/README.md` — new (work record; template-local, not forward-ported)

---

## [2.3.2-alpha] — 2026-10-05

Fixes from the blind acceptance check of 2.3.0/2.3.1.

### Fixed

- **`settings.json` now enforces the git invariants it states:** `deny` covers `git stash` (all
  writing forms), `git checkout -- .`, `git restore .` / `git restore -- .`, and the PowerShell
  variants plus `git reset --hard`. `git stash list` / `show` stay under `ask`.
- **The skill scaffold no longer registers as a live skill:** `.claude/skills/_template/SKILL.md`
  → `SKILL.md.template` (also no longer mirrored as a Codex skill).
- `AGENTS.md` explains that relative links inside a mirrored skill resolve from `.claude/skills/`.
- `init.sh` / `init.ps1` next-step hints list every extra and say to commit by pathspec after the
  first commit.

### Not ported (recorded)

- The source project's `run_project_hook.py` launcher (find Git Bash, run from the repo root). It
  exists for Codex hooks, which the template does not ship; Claude Code runs the template's hooks
  through its own Bash.

### Files

- `.claude/settings.json` — modified (deny entries only; on forward-port add the missing entries, keep the project's own)
- `.claude/skills/_template/SKILL.md` — renamed to `.claude/skills/_template/SKILL.md.template`
- `.claude/skills/README.md` — modified
- `AGENTS.md` — modified
- `docs/guide/customizing-skills.md` — modified (template guide; not forward-ported)
- `docs/guide/getting-started.md` — modified (template guide; not forward-ported)
- `init.sh` — modified (template-only)
- `init.ps1` — modified (template-only)
- `.agents/skills/_template/**` — regenerated mirror

---

## [2.3.1-alpha] — 2026-10-05

Two fixes found while forward-porting 2.3.0 into a live instance.

### Fixed

- **`.claude/agents/_template.md` no longer registers as a live agent.** Its `name:` line is
  commented out (uncomment it in your copy), so `agent-name` stops appearing in every session's
  agent roster. The fix came from an instance that had already made it.
- **`session-start.sh` prints multi-line critical rules readably:** an indented line continues the
  rule above it instead of becoming its own bullet.

### Files

- `.claude/agents/_template.md` — modified
- `.claude/hooks/session-start.sh` — modified
- `.codex/agents/*.toml` — unchanged (`_template.md` is skipped by the generator)
- `docs/tasks/v2.3-harvest/README.md` — modified (work record; template-local, not forward-ported)

---

## [2.3.0-alpha] — 2026-10-05

Harvest of the source project's `.claude/` evolution from 2026-07-20 to 2026-10-05, plus first-class
support for Codex and other `AGENTS.md` clients. The doctrine shift underneath: read the smallest
relevant source set, size ceremony by risk, keep existing approval, review independently only where
the risk calls for it, and say how every claim was obtained.

### Added

- **`/sup-autopilot`** — carries a task through design, implementation and verification in
  `full` / `semi` / `manual` mode. It changes approval cadence only; reading, delegation, model and
  verification policy stay in `CLAUDE.md`. Repair-handoff and resume rules included.
- **Codex / `AGENTS.md` parity.** `AGENTS.md` is a portable entry point that points at `CLAUDE.md`
  and tells other clients to read the path-scoped rules explicitly. `scripts/sync-agent-skills.sh`
  (+ `.ps1` twin, byte-identical output) mirrors `.claude/skills/` into `.agents/skills/` and
  generates `.codex/agents/*.toml` from `.claude/agents/*.md`; `--check` reports drift. `init`
  regenerates both mirrors after substitution. `.codex/config.toml` sets agent thread limits;
  `.codex/README.md` explains why no Codex hooks ship (bare `bash` resolves to WSL on Windows, and
  hook execution on Codex Desktop was never verified).
- **Field-report channel** `docs/feedback/README.md`: file one short report when friction cost
  retries; processing rounds at a threshold, refute-first discipline, rules-corpus weight check.
  The session-start banner counts unprocessed reports (`FEEDBACK_ROUND_THRESHOLD`, default 8).
- **`.claude/docs/multi-pc-workflow.md`** — several PCs or people on separate clones: what Git
  shares, per-PC values, daily routine, machine-contract change log.
- **Run-dashboard extra** (`extras/run-dashboard.md`, `extras/run-dashboard/`): a static,
  stdlib-only live view of a long run with per-run IDs (`RUN_DASHBOARD_ID`), served over http;
  60 unit tests.
- **Optional `/sup-claude-checkpoint-doctor`** — diagnoses the checkpoint hook and stale
  file-history data (sandboxed `HOME` in its tests).
- **`ELI5` output style** (language-neutral, optional).

### Changed

- **`CLAUDE.md`** restructured around the source project's compact policy: *Read for the task*
  table, *Completion and authorization*, *Execution and model selection* (capability-based model
  choice, `crew` = workload intent), *Verification* (with measured / inherited / inferred
  provenance), *Project knowledge*, *Several PCs and users*.
- **`.claude/critical-rules.txt`** now ships two enabled generic invariants: commit by exact
  pathspec on the commit itself, and no stash or bulk discard in a shared checkout.
- **Docs:** `development-workflow.md` (risk-sized lifecycle, brief + requirement manifest, blind
  acceptance, evidence-by-change table), `context-management.md` (proactive handoff points,
  `active.md` optional and ownership-checked), `subagent-orchestration.md` (2.5 → 12 KB: delegation
  gate, briefs, disjoint outputs, repair handoffs, cold-read, model by capability),
  `ask-style.md` and `interview-depth.md` (compacted: no quotas, no depth question by default),
  `socratic-loop.md`, `skill-authoring.md`, `hooks-reference.md`, `template-backport.md` (new
  guardrail rows: policy sections, critical rules, generated mirrors, feedback channel, tooling as
  extras; pathspec commit step).
- **Skills:** `sup-spec`, `sup-design-feature`, `sup-improve`, `sup-diagnose`, `sup-design-review`,
  `sup-code-review`, `sup-commit`, `sup-build`, `sup-test`, `sup-pr`, `sup-handoff` and
  `optional/sup-hook-check` merged with the source project's generic improvements (requirement
  manifests, risk-chosen reviewers, pathspec-on-commit and `index.lock` handling, zero tests run is
  not a pass, proactive handoffs). `sup-template-sync` no longer demands a clean tree (it refuses
  only when a file it must change is dirty), commits by pathspec on the commit, and regenerates the
  agent mirrors.
- **Agents:** all six generic agents plus `_index.md`, `README.md`, `_template.md`: body
  structure (Responsibility / Context / Deliverable / Constraints), `inherit` by default, no
  hard-coded model IDs, no minimum review panel.
- **Rules:** `docs.md` (page length, claims and citations), `repo-layout.md` (working-doc length),
  `tests.md` (two tiers, RED before fix, never weaken, "matched nothing" is not a pass).
- **Hooks:** `session-start.sh` (feedback count, skill-mirror drift, critical rules printed in
  full without comments), `session-stop.sh` (per-session dedupe with a `jq`-free fallback,
  `NOISE_RE` and `SESSION_LOG_ROTATE_BYTES` knobs, fixed an always-false header check),
  `pre-compact.sh` (`NOISE_RE` knob), `log-agent.sh` (wider agent-identity lookup, raw-payload log
  when unknown).
- `init.sh`, `init.ps1` and `scripts/find-placeholders.sh` include `AGENTS.md`;
  `scripts/enable-extra.sh` lists `run-dashboard`; `README.md`, `docs/README.md`,
  `docs/guide/customizing-skills.md`, `extras/README.md`, `.claude/output-styles/terse.md` updated
  to match.

### Not ported (stays in the source project)

Engine and editor tooling with its lease, the work-claims registry (engine-coupled; its generic part
landed as the git invariants), domain skills and specialists, `sup-vision` (external API),
`sup-video-review`, `sup-scripts-audit`, `context-audit`, Codex hooks.

### Files

- `AGENTS.md` — new
- `.codex/README.md` — new
- `.codex/config.toml` — new
- `.codex/agents/*.toml` — new (generated by `scripts/sync-agent-skills.sh`; regenerate, never merge)
- `.agents/skills/**` — new (generated mirror of `.claude/skills/`; regenerate, never merge)
- `scripts/sync-agent-skills.sh` — new
- `scripts/sync-agent-skills.ps1` — new
- `.claude/skills/sup-autopilot/SKILL.md` — new
- `.claude/skills/optional/sup-claude-checkpoint-doctor/SKILL.md` — new
- `.claude/docs/multi-pc-workflow.md` — new
- `.claude/output-styles/ELI5.md` — new
- `docs/feedback/README.md` — new
- `extras/run-dashboard.md` — new
- `extras/run-dashboard/README.md` — new
- `extras/run-dashboard/run_state.py` — new
- `extras/run-dashboard/dashboard.html` — new
- `extras/run-dashboard/index.html` — new
- `extras/run-dashboard/tests/test_run_dashboard.py` — new
- `CLAUDE.md` — modified
- `README.md` — modified
- `.claude/critical-rules.txt` — modified (header + two generic rules; on forward-port ADD the two git lines, never overwrite the project's own rules)
- `.claude/agents/README.md` — modified
- `.claude/agents/_index.md` — modified
- `.claude/agents/_template.md` — modified
- `.claude/agents/build-debugger.md` — modified
- `.claude/agents/design-clarifier.md` — modified
- `.claude/agents/design-critic.md` — modified
- `.claude/agents/llm-ai-specialist.md` — modified
- `.claude/agents/software-architect.md` — modified
- `.claude/agents/test-automation.md` — modified
- `.claude/docs/README.md` — modified
- `.claude/docs/ask-style.md` — modified
- `.claude/docs/context-management.md` — modified
- `.claude/docs/development-workflow.md` — modified
- `.claude/docs/hooks-reference.md` — modified
- `.claude/docs/interview-depth.md` — modified
- `.claude/docs/skill-authoring.md` — modified
- `.claude/docs/socratic-loop.md` — modified
- `.claude/docs/subagent-orchestration.md` — modified
- `.claude/docs/template-backport.md` — modified
- `.claude/hooks/log-agent.sh` — modified
- `.claude/hooks/pre-compact.sh` — modified
- `.claude/hooks/session-start.sh` — modified
- `.claude/hooks/session-stop.sh` — modified
- `.claude/output-styles/terse.md` — modified
- `.claude/rules/docs.md` — modified
- `.claude/rules/repo-layout.md` — modified
- `.claude/rules/tests.md` — modified
- `.claude/skills/README.md` — modified
- `.claude/skills/optional/sup-hook-check/SKILL.md` — modified
- `.claude/skills/sup-build/SKILL.md` — modified
- `.claude/skills/sup-code-review/SKILL.md` — modified
- `.claude/skills/sup-commit/SKILL.md` — modified
- `.claude/skills/sup-design-feature/SKILL.md` — modified
- `.claude/skills/sup-design-review/SKILL.md` — modified
- `.claude/skills/sup-diagnose/SKILL.md` — modified
- `.claude/skills/sup-handoff/SKILL.md` — modified
- `.claude/skills/sup-improve/SKILL.md` — modified
- `.claude/skills/sup-pr/SKILL.md` — modified
- `.claude/skills/sup-spec/SKILL.md` — modified
- `.claude/skills/sup-template-sync/SKILL.md` — modified
- `.claude/skills/sup-test/SKILL.md` — modified
- `docs/README.md` — modified
- `docs/guide/customizing-skills.md` — modified (template guide; not forward-ported)
- `extras/README.md` — modified
- `init.sh` — modified (template-only; not forward-ported)
- `init.ps1` — modified (template-only; not forward-ported)
- `scripts/enable-extra.sh` — modified
- `scripts/find-placeholders.sh` — modified
- `docs/tasks/v2.3-harvest/README.md` — new (the work record; template-local, not forward-ported)

(`template-version.txt` → `2.3.0-alpha` and this entry are release mechanics. A project whose
untracked `AGENTS.md`, `.agents/` or `.codex/` came from a client's automatic import should back
those up to `production/backups/` and take the generated versions.)

---

## [2.2.0-alpha] — 2026-07-20

New opt-in extra: **Ask-Your-Vault**, local semantic RAG search over the project's markdown vault
with a `/sup-ask` skill for cited answers. Back-ported from two template-derived projects where it
shipped and was measured. Purely additive — nothing in the core template references it, no hooks,
no settings, no rules; the core still stands alone.

### Added

- **`extras/ask-vault.md`** — the enable guide (this is what makes the extra discoverable:
  `enable-extra.sh` lists `extras/*.md`). Covers: copy the tree into `Tools/` (or `scripts/`),
  install torch from the right CUDA index BEFORE `sentence-transformers` (a plain `pip install torch`
  yields a CPU wheel and the first embed silently falls back to CPU; Blackwell/sm_120 needs cu128),
  set the log prefix + `include_globs`, first build (~2 GB model download), author `gold.jsonl` and
  run `eval.py --calibrate`, wire the `/sup-ask` skill, and a paste-ready `CLAUDE.md` "Asking the
  vault" snippet. Plus the honest limits: the measured floor trade-off table, the
  plausible-but-absent case retrieval provably cannot own, and the multilingual seam.
- **`extras/ask-vault/`** — the code tree, copied into `Tools/ask_vault/` at enable time.
  `params.py` (single source of truth for every tunable), `embed.py` (lazy e5 singleton +
  GPU-free `FakeEmbedder`), `corpus.py` (section chunker + page cards), `store.py` (sqlite-vec
  vec0 + FTS5 BM25 + trigram, atomic build/update swap), `search.py` (pure, import-safe
  `search()`), `index.py` (`build`/`update`/`stats`/`check`), `ask.py`, `eval.py`,
  `requirements.txt`, `gold.jsonl.example`, an operator `README.md`, and 33 GPU-free unit tests.
- **`extras/ask-vault/skills/sup-ask/SKILL.md`** — the driver skill, shipped inside the package for
  copying to `.claude/skills/sup-ask/`. Three phases: ensure-fresh → retrieve → compose. Phase 3 is
  written as the **honesty backstop, not a formatting step**: retrieval rejects off-domain questions
  but provably cannot reject a plausible-but-absent *project* topic, so the skill's grounding
  discipline is the only thing between confident neighbouring-system chunks and a fabricated answer.

### Changed

- **`extras/README.md`** — new table row for `ask-vault`, plus a note in "Adding a new extra" that an
  extra shipping code puts it in a sibling `extras/<name>/` directory (the `.md` guide is what makes
  it discoverable).
- **`scripts/enable-extra.sh`** — header comment lists `ask-vault` and points at `extras/*.md` as the
  authoritative list. No logic change; the script already globs the directory.

### Notes on the genericization

The two source implementations carried project-specific coupling. What was stripped, and what
became a knob instead:

- **Not ported:** the older project's spaced-review "study guard" (it withholds chunks from pages due
  for review). Genuinely useful there, meaningless elsewhere — the guide names it as the worked
  example of an extension layered on `search()` rather than merged into it.
- **New knobs:** `durable_roots` and `incident_path_prefixes` (were hardcoded `wiki/` and
  `wiki/debug/`); `params.cli_hint()` derives CLI paths from `__file__` so error messages name the
  tree's real location under either `Tools/` or `scripts/`.
- **Conservative defaults, loudly marked:** the honesty floors ship at the measured honesty-first
  point (0.84/0.84) rather than the reference project's recall-first 0.80/0.80, because an
  uncalibrated install should prefer "I don't know" over confidently wrong. `eval_min_hit_rate` ships
  loose (0.70) with per-stratum thresholds empty — a gate pinned above what a fresh corpus reaches is
  permanently red, and a permanently red gate gets ignored. Both carry RECALIBRATE-per-corpus notes
  with the measured trade-off tables.
- **`exclude_path_prefixes` ships empty** with the measured self-reference defect written into the
  comment: eval notes quote off-domain probe strings verbatim, so indexing them puts those words into
  the corpus vocabulary and defeats both honesty gates at once.
- **`LOG_PREFIX` ships as a working string** (`"VaultAsk:"`) with a SET-ME comment naming the
  log-category-prefix convention, **not** as a bracketed placeholder token: `init.sh` and
  `find-placeholders.sh` both scan only `.md/.sh/.ps1/.json/.txt/.example`, so a token in a `.py`
  would survive init verbatim and never be caught.
- **`lang="en"`** is kept as a documented seam; the guide describes agent-side query translation as
  the better-measured approach for multilingual vaults.

Verified: `python -m unittest discover -s extras/ask-vault/tests` → **33 tests, OK** (FakeEmbedder,
no GPU, no model download) against the packaged tree. 28 tests ported, 5 added for the new
genericization seams. A real index build, `eval.py` numbers, and live retrieval quality are
corpus-specific and are the enabling project's job — the guide's calibrate step covers them.

### Files

- `extras/ask-vault.md` — new (enable guide)
- `extras/ask-vault/README.md` — new (operator doc, travels with the code)
- `extras/ask-vault/params.py` — new
- `extras/ask-vault/embed.py` — new
- `extras/ask-vault/corpus.py` — new
- `extras/ask-vault/store.py` — new
- `extras/ask-vault/search.py` — new
- `extras/ask-vault/index.py` — new
- `extras/ask-vault/ask.py` — new
- `extras/ask-vault/eval.py` — new
- `extras/ask-vault/requirements.txt` — new
- `extras/ask-vault/gold.jsonl.example` — new
- `extras/ask-vault/tests/test_ask_vault.py` — new
- `extras/ask-vault/skills/sup-ask/SKILL.md` — new
- `extras/README.md` — modified (table row + "adding an extra that ships code")
- `scripts/enable-extra.sh` — modified (header comment only)
- `docs/tasks/ask-vault-extra/README.md` — new (the back-port work record; template-local, not
  forward-ported into projects)

(`template-version.txt` → `2.2.0-alpha` and this `CHANGELOG.md` entry are the release mechanics —
`/sup-template-sync` manages both itself and does not re-apply them from the list above. The extra is
**opt-in**: a forward-port should surface it as available, not install it.)

---

## [2.1.1-alpha] — 2026-07-08

Phase-2 validation follow-up: the `/sup-template-sync` SKILL prose contained two literal
bracketed placeholder tokens as meta-prose. On synced instances they tripped
`scripts/find-placeholders.sh` (permanent exit 1); on fresh `init.sh` instances the
substitution pass would mangle the skill's own documentation. Reworded to plain prose —
skill docs must never contain literal placeholder tokens.

### Files

- `.claude/skills/sup-template-sync/SKILL.md` — modified (de-tokenize meta-prose, 2 lines)

---

## [2.1.0-alpha] — 2026-07-08

Bound `active.md` growth and add automated forward-porting. Ports the SupProject active.md overflow
fix (schema-adapted to the template's seed shape) and introduces `/sup-template-sync` plus the
CHANGELOG `### Files` discipline that makes automated forward-porting possible. Additive — no
breaking changes to the public surface.

### Added

- **`trim-active-state.sh`** — caps `production/session-state/active.md` at 24 KB. On overflow it
  archives the full file losslessly to `production/session-logs/active-archive.YYYY-MM.md`, then
  rewrites active.md to its seed skeleton (3-line STATUS block + the single newest `>>>` pointer
  placed BELOW `<!-- /STATUS -->` + the empty section headers). Fast-path no-op under the cap (so the
  archive can never re-duplicate content), `mkdir` mutex + 2-min stale-lock breaker for parallel
  sessions, PID-unique tmp + atomic `mv`. Deps: `grep wc mkdir find mv date` only (Windows/git-bash
  safe). Wired into `session-start.sh` (trim-on-read, before the preview) and `session-stop.sh`
  (per-turn safety net).
- **`/sup-template-sync`** — forward-port skill that applies every upstream CHANGELOG entry newer than
  this project's `template-version.txt`, **semantically** (preserving substituted placeholders and a
  renamed skill prefix), gated by the generic-vs-specific back-port table, committing by explicit
  pathspec. The automated companion to the manual ritual in `docs/guide/back-port-from-upstream.md`.
- **CHANGELOG `### Files` discipline** — every entry from 2.1.0 on names every template file it
  touched; that list is what `/sup-template-sync` walks. Documented in
  `.claude/docs/template-backport.md` and noted atop this file.

### Fixed

- **`active.md` unbounded growth.** Port of SupProject `6eefe1acab` (the fix) + `66aeeaa26b`
  (concurrency hardening). Root cause upstream: a `sed '/<!-- \/STATUS -->/q'` cap tried to "keep only
  the STATUS block", but `/sup-handoff` prepended `>>> START HERE <<<` pointers **inside** the
  `<!-- STATUS -->…<!-- /STATUS -->` markers, so the truncation kept the WHOLE file and faithfully
  re-archived it on every rotation → exponential duplication, zero shrink. The template never shipped
  that broken inline cap, but it had **no** cap at all (active.md could grow without bound); this adds
  the correct rewrite-to-skeleton trim. `sup-handoff` §4 is updated to match: the pointer now goes
  BELOW `<!-- /STATUS -->`, never inside it (the statusline parses only the 3-line STATUS block).

### Files

- `.claude/hooks/trim-active-state.sh` — new
- `.claude/hooks/session-start.sh` — modified (call the trim before previewing active.md)
- `.claude/hooks/session-stop.sh` — modified (call the trim as a per-turn safety net)
- `.claude/skills/sup-handoff/SKILL.md` — modified (§4: START-HERE pointer BELOW `<!-- /STATUS -->`)
- `.claude/skills/sup-template-sync/SKILL.md` — new
- `.claude/skills/README.md` — modified (register `/sup-template-sync` in the Ops roster)
- `.claude/docs/hooks-reference.md` — modified (trim-active-state.sh entry + session-start/stop rows)
- `.claude/docs/context-management.md` — modified (the 24 KB cap / auto-trim lifecycle)
- `.claude/docs/template-backport.md` — modified (the `### Files` discipline note)
- `docs/guide/memory-patterns.md` — modified (self-bounding active.md note + overflow troubleshooting)
- `docs/guide/back-port-from-upstream.md` — modified (automated forward-port path callout: `/sup-template-sync`)
- `CLAUDE.md` — modified (session-workflow note: active.md is capped + auto-trimmed; Stop hook, not SessionEnd)
- `.claude/docs/development-workflow.md` — modified (handoff pointer: one `>>>` line BELOW `<!-- /STATUS -->`, not "atop")

(`template-version.txt` → `2.1.0-alpha` and this `CHANGELOG.md` entry are the release mechanics —
`/sup-template-sync` manages both itself and does not re-apply them from the list above.)

---

## [2.0.0-alpha] — 2026-07-01

Major modernization: adopt the question-driven design pipeline and task-first working docs from
upstream. Breaking in shape (the `docs/` and `wiki/` layouts changed, rules auto-load by path instead
of `@`-import), hence the major bump. The init system, versioning, extras, and session-state
machinery are unchanged.

### Added

- **Question-engine spine** in `.claude/docs/` (10 new docs): `ask-style`, `socratic-loop`,
  `interview-depth`, `ambiguity-checks`, `development-workflow` (the gated pipeline), `iteration-loops`,
  `skill-authoring`, `subagent-orchestration`, `live-tool-orchestration`, `template-backport`.
- **Pipeline skills:** `/sup-spec` (interview-and-route front door), `/sup-improve`, `/sup-diagnose`, `/sup-handoff`.
- **Clean-context review agents:** `design-clarifier`, `design-critic`. `llm-ai-specialist` promoted
  from optional to default (now 6 default agents), with an `_index.md` roster.
- **Rules:** `repo-layout.md` (Scripts/Tools/docs/wiki/production boundaries) and `code-standards.md`
  (language-agnostic naming / logging / no-magic-values / test-location, tuned per `[PRIMARY_LANGUAGE]`).
- **Hooks:** `log-skill.sh` (skill telemetry), `validate-bash.sh` (force-push + BOM safety),
  `validate-skill-prefix.sh` (NO-OP when `[SKILL_PREFIX]` is empty), `claude-checkpoint.sh` promoted
  to default.
- **`.claude/critical-rules.txt`** — always-on invariants, printed at session start.
- **Task-first `docs/`:** `docs/README.md` (the rule), `docs/tasks/_template/` (feature `design.md`
  and non-feature `README.md` anchors), `docs/tasks/README.md`, `docs/_archive/tasks/`.
- **Placeholders** `[SKILL_PREFIX]` and `[CLASS_PREFIX]` wired into `init.sh` and `init.ps1`.

### Changed

- **`CLAUDE.md`** — rules now auto-load by `paths:` scope (the `@`-import block is gone); reading
  order leads with `critical-rules.txt` + context-management; documents the `/sup-spec` front door.
- **Memory convention** refreshed to one-home-per-fact with typed frontmatter
  (`user` | `feedback` | `project` | `reference`), pointers-not-copies, quarterly consolidation.
- **Template-usage guides** moved to `docs/guide/` so `docs/` root is task-first working docs.
- **`README.md` / `START_HERE.md`** updated for the new surface, the paths-scoped rule model, and the
  moved guide paths.

### Removed

- `wiki/architecture/` and `wiki/features/` — dissolved. ADRs now live inline in the doc/rule they
  govern; feature designs live in `docs/tasks/<name>/design.md` and fold into a wiki domain page on ship.

---

## [1.2.0-alpha] — 2026-05-02

Visibility for CLI-launched Claude sessions in third-party review tools.

### Added

- **`claude-checkpoint.sh`** (opt-in, `PreToolUse(Edit|MultiEdit|Write)`) — writes file-history snapshots in the format used by Claude Desktop / Claude Code IDE plugins. Backs up the BEFORE-state of every edited file to `~/.claude/file-history/<session_id>/<sha256-first-16>@v<n>` and appends a `file-history-snapshot` JSONL entry to the active session transcript. Without this, file-history is empty for standalone-CLI sessions because only the IDE entrypoint writes checkpoints (verified empirically: Claude Code CLI sessions have JSONL transcripts but no file-history dirs; only sessions with `entrypoint:"claude-desktop"` populate file-history).

  This makes external review tools work for CLI sessions without porting them. Confirmed format-compatibility target: panfotis/claude-changes VS Code extension. Future Rider / IntelliJ ports of the same pattern would also work for free.

### Schema reverse-engineered (2026-04-30 sample)

```json
{"type":"file-history-snapshot","messageId":"<uuid>","snapshot":{
  "messageId":"<uuid>",
  "trackedFileBackups":{"<abs_path>":{
    "backupFileName":"<sha256-first-16>@v<n>","version":<n>,"backupTime":"<iso>"
  }},
  "timestamp":"<iso>"
},"isSnapshotUpdate":<bool>}
```

### Edge cases handled in the hook

- `jq` absent → grep/sed fallback for both `tool_input.file_path` and `session_id`
- `session_id` missing from stdin → fall back to most-recent JSONL in the project's `~/.claude/projects/<dir-name>/`
- Project dir naming: `pwd` gives `/d/...` on Git Bash; the hook uses `pwd -W` so the `[^a-zA-Z0-9]→-` replacement matches Claude Code's own `D--...` scheme
- Write to a new file (no BEFORE-state) → empty backup so the plugin shows "added"
- Concurrent JSONL appends → atomic O_APPEND on small lines (POSIX guarantee for sub-PIPE_BUF writes)
- UUID generation → `uuidgen` / `python -c uuid` / `/dev/urandom` fallback ladder

### Notes

- Hook is **opt-in** under `.claude/hooks/optional/`. Enable by adding a PreToolUse(Edit|MultiEdit|Write) entry to `settings.json`.
- Complementary to `claude-shadow-commit.sh` — the shadow-commit hook gives you git history; this hook gives you the IDE-plugin-compatible review UX. Both can run simultaneously.
- Cross-platform — works on Linux and macOS too (no Windows-only PowerShell). Git Bash `pwd -W` is detected gracefully.

---

## [1.1.0-alpha] — 2026-04-20

Hook performance + ergonomics back-port from upstream SupProject. No breaking changes to the public surface — all defaults preserve v1.0.0-alpha behavior. Domain-specific SupProject logic (UE5 / Mass / BOM checks on C++ headers) stripped during port; patterns retained.

### Added

- **Log rotation** (1 MB threshold, monthly archive bucket) in `session-stop.sh` and `log-agent.sh`. Archives named `session-log.YYYY-MM.md` / `agent-audit.YYYY-MM.log`. Keeps grep / shadow-commit / statusline fast as the project ages.
- **`summarize_filelist` helper** in `pre-compact.sh` and `session-stop.sh`. Optional `NOISE_RE` regex (default empty = no filter) hides high-churn paths from the compaction dump / session log. Projects with generated file churn (UE5 `__ExternalActors__`, lockfiles, Terraform state) can enable the filter by editing the regex.
- **`validate-bash.sh`** (opt-in) — consolidated replacement for `validate-commit.sh` + `validate-push.sh`. One bash / jq startup per Bash tool call instead of two (~220 ms saved). Both paths preserved: secret-scan + build reminder on `git commit`, protected-branch warning on `git push`.
- **`notify-build-done.sh`** (opt-in) — Windows desktop toast on build / test completion. Parameterized via `BUILD_COMMANDS` env var (default `^$` = no-op until configured). Common presets commented at top of script: npm / cargo / go / make / gradle / mvn / dotnet / pytest / Windows `.bat`.
- **Fast-path early-exit** in `claude-shadow-commit.sh` via configurable `TRACKED_EXTS` array at top of script. Default `(.md)` — safe universal. Projects add languages to taste. Saves ~3s per non-tracked edit.
- **Targeted `git add -- <file>`** in `claude-shadow-commit.sh` when the tool's target file is parseable from stdin (~100 ms vs ~2s for the full allowlist walk). Falls back to the allowlist walk only when stdin is absent / unparseable (defense in depth).
- **Feature-prefixed shadow commits.** `claude-shadow-commit.sh` pulls `Feature:` from `active.md`'s STATUS block and prepends `[Feature] file +X/-Y (+N more)` to each commit subject. Capped at 60 chars with ellipsis.

### Changed

- `session-stop.sh` and `pre-compact.sh` now pipe file lists through `summarize_filelist` instead of dumping raw. Noise filter is off by default; existing output for projects with no churn is unchanged.
- `hooks-reference.md` rewritten: split always-on vs opt-in, added fast-path / targeted-ops / consolidation guidance, documented the log-rotation policy and `tool_response.exit_code` JSON shape.

### Removed

- `validate-commit.sh` and `validate-push.sh` — consolidated into `validate-bash.sh`. Deleted outright (pre-1.0 alpha, no backward-compat promise yet). Update any `settings.json` wirings to call `validate-bash.sh` instead.

### Fixed

- **`notify-build-done.sh` jq fallback now parses `exit_code`.** Previous version of the upstream hook's fallback path (grep/sed without jq) silently returned `exit_code=0`, so every build toast reported OK even when the build failed. The template ships with the fix in place.

---

## [1.0.0-alpha] — 2026-04-19

Initial template, extracted and genericized from an internal application-development project after the 2026-04-18 Claude Integration Refresh. All project-specific references removed; patterns retained.

### Added

- **Claude Code infrastructure** (`.claude/`):
  - `settings.json` with permissions tiers (`allow`/`ask`/`deny`), hooks wiring, statusline, `outputStyle` slot, `env` slot
  - `settings.local.json.example` — per-developer overrides
  - `.mcp.json.example` — scaffold for MCP servers
  - `statusline.sh` (+ `statusline.ps1` fallback) — reads `production/session-state/active.md` STATUS block
- **Hooks** (`.claude/hooks/`):
  - Always-on: `session-start.sh`, `pre-compact.sh`, `session-stop.sh`, `log-agent.sh`
  - Opt-in (`hooks/optional/`): `validate-commit.sh`, `validate-push.sh`, `claude-shadow-commit.sh`
- **Agents** (`.claude/agents/`):
  - `software-architect.md`, `build-debugger.md`, `test-automation.md`
  - Optional: `agents/optional/llm-ai-specialist.md`
  - `_template.md` + `README.md`
- **Skills** (`.claude/skills/`):
  - Default (13): `sup-session-start`, `sup-design-feature`, `sup-design-review`, `sup-code-review`, `sup-commit`, `sup-pr`, `sup-review-pr`, `sup-release-notes`, `sup-incident`, `sup-architecture-decision`, `sup-tech-debt`, `sup-test`, `sup-build`
  - Optional (7): `sup-shadow-log`, `sup-shadow-reset`, `sup-hook-check`, `sup-test-coverage-delta`, `sup-feature-triage`, `sup-scope-check`, `sup-reverse-document`
  - `_template/` + `README.md`
- **Rules** (`.claude/rules/`):
  - `_template.md`, `docs.md`, `tests.md`, `commits.md`, `build.md`
- **Docs** (`.claude/docs/`):
  - `context-management.md` (file-is-memory philosophy, language-neutral)
  - `hooks-reference.md`
- **Output styles** (`.claude/output-styles/`):
  - `terse.md`, `verbose.md`, `review.md`
- **Wiki skeleton** (`wiki/`):
  - `index.md`, `log.md`, `overview.md`, `_template-page.md`, `README.md`
  - `features/_template/design.md`
  - `architecture/README.md`, `notes/README.md`
- **Session state** (`production/session-state/active.md`) — pre-seeded empty template
- **Memory docs** (`memory/`):
  - `README.md` — points to user-scoped Claude memory dir, explains path resolution per-OS
  - `MEMORY.md` — editable index with commented examples
- **Source archive** (`.raw/README.md`) — optional plugin-dependent ingest folder
- **Extras catalog** (`extras/`) — opt-in feature guides:
  - `README.md`, `obsidian-plugin.md`, `shadow-branch.md`, `mcp-servers.md`
- **User docs** (`docs/`) — template consumer guides:
  - `getting-started.md` (Day 1 / Week 1 / Month 1 progressive disclosure)
  - `customizing-agents.md`, `customizing-skills.md`, `writing-rules.md`, `memory-patterns.md`, `back-port-from-upstream.md`
- **Bootstrap scripts** (`scripts/`):
  - `find-placeholders.sh` — scan for unresolved `[PLACEHOLDER]` markers
  - `memory-path.sh` — resolve user-scoped Claude memory dir
  - `enable-extra.sh` — apply opt-in feature snippets
  - `check-template-updates.sh` — diff against upstream CHANGELOG
- **Init scripts** (root): `init.sh` + `init.ps1` — interactive placeholder substitution
- **Version marker**: `template-version.txt` (plain-text semver)

### Placeholders

Users substitute the following at init time:
- `[PROJECT_NAME]`
- `[PROJECT_DESCRIPTION]`
- `[BUILD_COMMAND]`
- `[TEST_COMMAND]`
- `[LOG_CATEGORY_PREFIX]`
- `[PRIMARY_LANGUAGE]`

### Decisions

Locked decisions are documented in `PLAN.md` (to be generated once the SupTemplate location is bootstrapped).

### Known limitations

- Hooks assume Bash (`#!/usr/bin/env bash`). Windows users run via Git Bash. A PowerShell mirror is provided for `statusline` and `init` only.
- `claude-obsidian` plugin workflow is opt-in; wiki structure ships regardless.
- Shadow-branch commit workflow is opt-in; skills `sup-shadow-log` and `sup-shadow-reset` live in `skills/optional/`.
