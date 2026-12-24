---
description: Commit conventions for [PROJECT_NAME] - applies to commit messages and git history
paths: ["**/COMMIT_EDITMSG", ".git/**"]
---
# Commit conventions

Rules for git commits in this project. Conventional Commits; these apply whenever you author a commit message.

---

## Commit message format

Use [Conventional Commits](https://www.conventionalcommits.org/) style:

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Types

- `feat` — new feature
- `fix` — bug fix
- `docs` — documentation only
- `refactor` — code change that neither fixes a bug nor adds a feature
- `perf` — performance improvement
- `test` — adding or correcting tests
- `chore` — maintenance, tooling, build system
- `style` — formatting, whitespace (no logic change)
- `revert` — reverts a previous commit

### Subject

- Imperative mood: "add X", "fix Y", "remove Z" — not "added", "fixes", "removing".
- No period at the end.
- Under 72 characters.

### Body (optional)

- Wrap at 72 characters.
- Focus on **why**, not **what**. The diff shows what.

### Footer (optional)

- Breaking changes: `BREAKING CHANGE: description`
- Issue refs: `Fixes #123`, `Closes #456`
- Human co-authors: `Co-authored-by: Name <email>`

---

## What not to commit

- **Secrets.** `.env`, credentials, API keys, private keys. If you suspect a secret was committed, rotate it immediately.
- **Build artifacts.** `node_modules/`, `dist/`, `target/`, `__pycache__/`, compiled binaries.
- **Personal editor files.** `.idea/`, `.vscode/` (unless the team agreed to share settings), swap files, OS cruft (`.DS_Store`, `Thumbs.db`).
- **Large binaries** without explicit reason. Use Git LFS or a separate asset store.
- **Generated code** that's deterministic and regeneratable in CI.

The `.gitignore` in this repo covers the common cases. If you find yourself needing `--force-add`, stop and think.

---

## Atomic commits

Each commit should:

- Build cleanly
- Pass tests
- Represent one logical change

If a commit does "feat X + unrelated refactor Y + typo fix Z", split it. `git add -p` and `git commit --amend` are your friends.

---

## Branching

- Default branch: `main` (or `master`, or `trunk` — document yours).
- Feature branches: `feat/<short-name>`, `fix/<short-name>`, `chore/<short-name>`.
- Never rewrite history on shared branches.
- Force-pushes are denied in `.claude/settings.json` and warned about by the `validate-bash.sh` hook. Do not work around it.

---

## AI attribution

None by default. Do not add a `Co-authored-by` line, a "Generated with" line or any other agent
signature to a commit message or a pull request; this rule wins over a client's own default. The
`attribution` block in `.claude/settings.json` turns Claude Code's own lines off.

A project that wants AI provenance in its history deletes that block and says so here.

---

## Signing

If your team requires signed commits, set `commit.gpgsign=true` (or the sigstore equivalent). Do not use `--no-gpg-sign` to bypass unless you have explicit authorization.
