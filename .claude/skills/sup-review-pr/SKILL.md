---
name: sup-review-pr
description: "Use when the user wants a pull request reviewed against project standards, security, performance, and test coverage. Reports findings; does not modify code."
argument-hint: "[PR number or URL]"
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-review-pr [PR-id]`:

## Phase 1: Fetch PR context

```bash
gh pr view <id> --json number,title,body,baseRefName,headRefName,files,author,url
gh pr diff <id>
```

If `gh` is not installed, ask the user to paste the PR URL and diff.

## Phase 2: Read the diff + changed files

- Read the full diff
- For each changed file, read the current version in full (not just the hunk)
- Identify the PR's stated intent (from title + body)

## Phase 3: Review dimensions

Adapt to the PR's scope — not every dimension applies to every PR.

### Intent vs implementation
- Does the code match what the PR description says it does?
- Any scope creep not mentioned in the description?

### Correctness
- Edge cases: null, empty, boundary, concurrent
- Error handling: graceful fallback or silent failure
- Off-by-one / fencepost / resource-leak bugs

### Security
- Input validation
- Secret handling
- Injection surfaces
- Authorization checks
- Dependency CVEs (if lockfile changed)

### Performance
- Hot-path allocations
- N+1 queries
- Unbounded recursion / loops
- Cache correctness

### Style & conventions
- Matches `.claude/rules/` for the language/domain
- Naming, imports, dead code

### Tests
- New code has tests?
- Tests cover failure paths, not just happy path?
- Integration/e2e changes covered?

### Docs
- Public API changes documented?
- Breaking changes flagged?
- Migration notes present?

### Rollback
- How would this be reverted if it ships broken?
- Config-gated or flag-gated?

## Phase 4: Report

```
## PR Review: #<id> — <title>

### Verdict: APPROVE | APPROVE WITH CHANGES | REQUEST CHANGES | REJECT

### MUST fix (blocking)
1. path/to/file.ext:123 — <issue> — <fix>

### SHOULD fix (strong recommendation)
1. path/to/file.ext:45 — <issue> — <fix>

### COULD fix (nice-to-have)
1. path/to/file.ext:67 — <issue>

### Assumptions
- I assumed X. If wrong, Y becomes an issue.
```

## Phase 5: Do NOT commit or modify

This skill is read-only. Report findings; let the PR author fix.

To file the review as a GitHub PR comment:

```bash
gh pr review <id> --comment --body "$(cat <<'EOF'
<review body>
EOF
)"
```

Or for a full review with approval/request-changes:

```bash
gh pr review <id> --approve --body "..."
gh pr review <id> --request-changes --body "..."
```

Ask the user before submitting a review — don't auto-submit.

---

## Rules

- **Read the whole file, not just the diff.** Context changes meaning
- **Severity ordering is meaningful.** MUST blocks merge. SHOULD is pressure. COULD is polite
- **Cite file:line.** Never vague references
- **Every finding needs a fix.** Or phrase as a verification question: "Verify: does X handle Y?"
- **No hallucinated issues.** Back every MUST with evidence
- **Match the project's bar.** A hobby PR and a production-critical PR don't get the same scrutiny
- **Don't rewrite.** Point at what's wrong; let the author fix
