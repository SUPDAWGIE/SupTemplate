# Back-porting from upstream

The template evolves. Your project doesn't automatically track. This doc explains how to cherry-pick improvements from upstream into your already-customized local copy.

---

## When to back-port

- A new hook, skill, or agent ships upstream and it's useful for your project
- A bug fix in a shipped skill / hook
- A new opt-in extra that fits your workflow

---

## Realistic cadence

**Solo / small team:** check quarterly, back-port highlights. Don't try to mirror every upstream change.

**Active project:** monthly check is reasonable. More often than that is usually overkill.

**Stale project:** if you haven't touched the template for a year, the diff will be large. Plan a dedicated half-day to evaluate and cherry-pick rather than rushing.

---

## Check for updates

```bash
# Optional: set UPSTREAM_URL to the raw CHANGELOG.md of the template repo
export UPSTREAM_URL=https://raw.githubusercontent.com/<upstream>/SupTemplate/main/CHANGELOG.md

./scripts/check-template-updates.sh
```

Output:

```
Local template version: 1.0.0-alpha
Upstream latest version: 1.2.0

Upstream has changed. Recent entries:
---
## [1.2.0] — 2026-06-01
  ...
## [1.1.0] — 2026-05-10
  ...
---
```

---

## Back-port workflow

### 1. Read the upstream CHANGELOG

Understand what changed. Entries are grouped by type (Added / Fixed / Changed / Removed / Breaking). Focus on the ones that affect your project.

### 2. Diff the actual files

Fetch the upstream template to a sibling directory:

```bash
git clone <upstream-url> /tmp/suptemplate-upstream
```

Diff against your local:

```bash
diff -r .claude /tmp/suptemplate-upstream/.claude
```

Or with a prettier tool:

```bash
diff --brief -r .claude /tmp/suptemplate-upstream/.claude
```

…to get a file-level summary. Then drill in on changed files.

### 3. Cherry-pick

For each change you want:

- **New file upstream:** copy to your project, customize placeholders
- **Modified existing file:** merge manually. If you've customized the file, preserve your customizations
- **Removed file:** consider whether to remove yours too (usually yes, if the file is infrastructure)

### 4. Update your `template-version.txt`

```bash
echo "<version-you-back-ported-to>" > template-version.txt
```

Even if you didn't back-port everything — record the version you evaluated against so the next check-updates run is relative to this point.

### 5. Add to CHANGELOG

Add an entry to YOUR project's `CHANGELOG.md`:

```markdown
## [unreleased]

### Changed
- Back-ported from SupTemplate 1.2.0:
  - New `/commit` skill
  - Fixed bug in `claude-shadow-commit.sh` (upstream commit abc123)
- Did NOT back-port:
  - New `/design-dashboard` skill (not relevant for our workflow)
```

Future-you will thank you for the log.

### 6. Commit

```
chore: back-port from SupTemplate 1.2.0 — new /commit, shadow hook fix
```

---

## What to customize back in

After back-porting, re-apply your project's customizations:

- Placeholders (`[PROJECT_NAME]`, `[BUILD_COMMAND]`, etc.) — re-run `init.sh` if many files changed, or fix by hand
- Project-specific rules you added to `.claude/rules/`
- Project-specific agents or skills

Re-run `./scripts/find-placeholders.sh` to catch what you missed.

---

## What NOT to back-port

- Upstream's placeholders you've already replaced. Your values stay.
- Opt-in extras you don't use. Skip them.
- Documentation that's been customized to your project.

---

## When upstream and local conflict

Sometimes upstream fixes a bug in a file you've heavily customized. Options:

1. **Take upstream, re-apply your customization.** Best if the upstream fix is significant.
2. **Port the fix by hand into your customized file.** Best if your customization is more extensive than the upstream change.
3. **Ignore the upstream fix.** Valid if your customization already addresses the issue.

Document the decision in your `CHANGELOG.md` so future-you remembers.

---

## Related

- `CHANGELOG.md` — your project's version history
- `template-version.txt` — the upstream version marker
- `scripts/check-template-updates.sh` — version-drift check
