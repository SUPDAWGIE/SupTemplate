# Back-porting from upstream

The template evolves; your project doesn't automatically track it. And your project's own `.claude/` accrues infra improvements that future projects would want by default. This is the **bidirectional back-port ritual** — the user-facing companion to [`.claude/docs/template-backport.md`](../../.claude/docs/template-backport.md), which has the full generic-vs-specific test.

The ritual runs both ways:

- **Forward-port (template → project):** pull an upstream improvement into your already-customized copy.
- **Back-port (project → template):** harvest a generic improvement you made in your project back into the template so the next project gets it for free.

---

## Realistic cadence

- **Solo / small team:** check quarterly, take the highlights. Don't mirror every change.
- **Active project:** a monthly check is reasonable.
- **Stale project:** if you haven't touched the template in a year, plan a dedicated half-day to evaluate rather than rushing.

---

## Check for drift

```bash
# Point UPSTREAM_URL at the template's raw CHANGELOG.md
export UPSTREAM_URL=https://raw.githubusercontent.com/<upstream>/SupTemplate/main/CHANGELOG.md

./scripts/check-template-updates.sh
```

It compares your local `template-version.txt` (for example `2.0.0-alpha`) against the upstream CHANGELOG's latest version and prints the entries you're missing:

```
Local template version: 2.0.0-alpha
Upstream latest version: 2.1.0

Upstream has changed. Recent entries:
---
## [2.1.0] — ...
---
```

(With no `UPSTREAM_URL` set it explains how to configure one and exits.)

---

## Forward-port workflow (template update → your project)

> **Automated path (template ≥ 2.1.0):** run **`/sup-template-sync`**. It reads your
> `template-version.txt`, walks every upstream CHANGELOG entry newer than it, and applies each
> entry's `### Files` list **semantically** — merging the behavioral change while preserving your
> placeholders, renamed skill prefix, and domain-payload knobs — then bumps the stamp and commits by
> pathspec. It STOPS and defers to the manual steps below for any entry that predates the `### Files`
> discipline (before 2.1.0). The manual workflow here is the fallback and the way to understand what
> the skill does.

### 1. Read the upstream CHANGELOG

Entries are grouped Added / Changed / Removed / Fixed. Focus on what affects your project.

### 2. Diff the actual files

```bash
git clone <upstream-url> /tmp/suptemplate-upstream
diff --brief -r .claude /tmp/suptemplate-upstream/.claude   # file-level summary
```

Then drill into the changed files.

### 3. Take the generic version, re-attach your payload

For each change you want:

- **New file upstream:** copy it in, then re-apply your placeholders and domain payload.
- **Modified existing file:** merge manually. The template ships generic infra behind configurable knobs with safe no-op defaults (e.g. a noise regex, tracked extensions, build commands, protected branches) — take the upstream generic version, then re-set the knobs to your project's values.
- **Removed file:** consider removing yours too (usually yes, if it's infrastructure).

### 4. Update `template-version.txt`

```bash
echo "<version-you-evaluated-against>" > template-version.txt
```

Record the version even if you didn't take everything, so the next check is relative to this point.

### 5. Log it and commit

Add an entry to YOUR project's `CHANGELOG.md`:

```markdown
## [unreleased]

### Changed
- Forward-ported from SupTemplate 2.1.0:
  - <what you took>
- Did NOT take:
  - <what you skipped and why>
```

```
chore: forward-port from SupTemplate 2.1.0 — <summary>
```

### 6. Re-verify

```bash
./scripts/find-placeholders.sh   # catch any placeholder you missed
```

Re-run your own tests/hooks to confirm nothing regressed.

---

## Back-port workflow (your generic improvement → the template)

When you improve a hook / agent / skill / rule / doc in your project and the improvement is **not** project-specific, flow it back.

**The test for every file:** would this help a project in a completely different domain, unchanged (or with a config knob flipped)? If yes, it back-ports. If it encodes a domain fact (a specific language, framework, layout, naming convention, or build tool), it stays in your project.

Roughly what back-ports (full table in [`.claude/docs/template-backport.md`](../../.claude/docs/template-backport.md)):

- **Yes:** the shipped hooks, the `.claude/docs/*` spine, output styles, the four generic agents (`software-architect`, `build-debugger`, `test-automation`, `llm-ai-specialist`), generic rules (`commits.md`, `build.md`, `docs.md`, `tests.md`), and the generic workflow skills.
- **No:** domain specialists, language/framework-specific rules and validator hooks, and anything carrying your domain payload.

To do it:

1. Ask `llm-ai-specialist` to harvest the improvement, stripping everything project-specific and keeping the pattern behind a configurable knob with a safe no-op default.
2. Review the diff in the template. Syntax-check any shell: `bash -n .claude/hooks/**/*.sh`.
3. Bump `template-version.txt` (PATCH = fix, MINOR = new capability, MAJOR = breaking).
4. Prepend a `CHANGELOG.md` entry (Added / Changed / Removed / Fixed).
5. Commit in the template: `v{VERSION}: short summary`.

---

## When upstream and local conflict

Sometimes upstream fixes a bug in a file you've heavily customized. Options:

1. **Take upstream, re-apply your customization** — best if the upstream fix is significant.
2. **Port the fix by hand into your customized file** — best if your customization is more extensive than the upstream change.
3. **Ignore the upstream fix** — valid if your customization already addresses it.

Document the decision in your `CHANGELOG.md`.

---

## Related

- [`.claude/docs/template-backport.md`](../../.claude/docs/template-backport.md) — the canonical ritual + the full generic-vs-specific table
- `CHANGELOG.md` — your project's version history
- `template-version.txt` — the upstream version marker
- `scripts/check-template-updates.sh` — the drift check
