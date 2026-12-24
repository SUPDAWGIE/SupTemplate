---
name: sup-hook-check
description: "Use to verify that Claude Code hooks configured in .claude/settings.json actually fire, e.g. after a hook is edited or added, or during an infrastructure audit. Reports any hook that looks silent or broken."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-hook-check`:

## Purpose

Silent hooks are the worst kind of failure: they look wired in `.claude/settings.json` but never fire
(wrong env var name, stdin not consumed, script exits early, a shim whose target is missing). This
skill catches that class of bug by verifying the scripts exist, looking for evidence of recent fires,
and smoke-testing the ones that leave no passive trace. The hook roster and each hook's purpose live
in [`.claude/docs/hooks-reference.md`](../../../docs/hooks-reference.md).

## Phase 1: Enumerate configured hooks

Read `.claude/settings.json` and list every hook registered under the top-level `hooks` key
(`.hooks.*[].hooks[].command`). For each, record: event (`SessionStart`, `PreCompact`, `Stop`,
`SubagentStart`, `SubagentStop`, `PreToolUse`, `PostToolUse`, `UserPromptSubmit`), matcher, command,
and timeout. Compare against the hooks reference: a documented default hook missing from
`settings.json`, or a wired hook the reference does not mention, is a finding.

If the file is missing or has no hooks, report and exit.

## Phase 2: Verify the scripts exist

For each hook command (e.g. `bash .claude/hooks/session-start.sh`):
- Does the script file exist?
- Does it pass `bash -n` (syntax check)?
- Does the shebang match the command prefix (`bash` vs `zsh`)?
- Is it a forwarding shim? Then check that its target exists too: a shim that exits 0 when its
  target is missing never fails loudly (the default `claude-checkpoint.sh` works this way).

Report missing, unparseable or dangling scripts immediately.

## Phase 3: Check fire evidence

Each hook leaves a different footprint. Map each configured hook to its evidence and check the most
recent entry (adjust the paths if the project changed its hooks):

| Hook (template default) | Evidence of firing |
|---|---|
| `session-start.sh` | `production/session-state/active.md` exists, or session logs show session-start output |
| `pre-compact.sh` | recent line in `production/session-logs/compaction-log.txt` |
| `session-stop.sh` | recent `## Session End:` header in `production/session-logs/session-log.md` |
| `log-agent.sh` | recent line in `production/session-logs/agent-audit.log` |
| `log-skill.sh` | recent line in `production/session-logs/skill-usage.log` |
| `claude-checkpoint.sh` | recent `*@v*` backups under `~/.claude/file-history/<session>/`; run `/sup-claude-checkpoint-doctor` for the full audit |
| `validate-bash.sh` | no passive log; see Phase 4 |
| `bat-crlf.sh` | no passive log; a `.bat` / `.cmd` you just wrote has CRLF line endings |
| `validate-skill-prefix.sh` | no passive log; see Phase 4 (a no-op by design when no skill prefix is configured) |
| an opt-in notify hook | no passive log; see Phase 4 |

For log-backed hooks, compute "days since last fire":

```bash
tail -1 production/session-logs/compaction-log.txt 2>/dev/null
grep -h "^## Session End:" production/session-logs/session-log.md 2>/dev/null | tail -3
tail -1 production/session-logs/agent-audit.log 2>/dev/null
tail -1 production/session-logs/skill-usage.log 2>/dev/null
```

Anything > 30 days stale → flag as suspect (but see Rules: stale ≠ broken).

## Phase 4: Live smoke-test the silent-risk hooks

For hooks that leave no passive footprint, pipe a fake tool-input JSON on stdin and verify they
produce the expected stdout/stderr and exit code. Adapt the payloads to this project's actual hooks;
the pattern:

```bash
# validate-bash: warns on a risky git command (force-push to a protected branch), silent otherwise
echo '{"tool_input":{"command":"git push --force origin main"}}' | bash .claude/hooks/validate-bash.sh; echo "exit=$?"
echo '{"tool_input":{"command":"ls"}}'                           | bash .claude/hooks/validate-bash.sh; echo "exit=$?"  # expect silent

# validate-skill-prefix: reads the file's name: line, so feed it a throw-away SKILL.md.
# Expect a nudge + exit 2 for an unprefixed name when a prefix is configured, silent exit 0 otherwise.
TMP="$(mktemp -d)"; mkdir -p "$TMP/.claude/skills/example"
printf -- '---\nname: example\n---\n' > "$TMP/.claude/skills/example/SKILL.md"
echo "{\"tool_input\":{\"file_path\":\"$TMP/.claude/skills/example/SKILL.md\"}}" | bash .claude/hooks/validate-skill-prefix.sh; echo "exit=$?"
rm -rf "$TMP"

# an opt-in notify hook: silent for non-matching commands, fires on the configured build/test command
echo '{"tool_input":{"command":"ls"}}' | bash .claude/hooks/<notify>.sh 2>&1
echo '{"tool_input":{"command":"[BUILD_COMMAND]"},"tool_response":{"exit_code":0}}' | bash .claude/hooks/<notify>.sh 2>&1
```

A smoke test must not touch real state: point any hook that writes (logs, backups, snapshots) at a
throw-away session id or scratch path and clean up after it. If a hook produces empty output when it
shouldn't, or a non-zero exit where it should never block → that hook is broken.

## Phase 5: Report

```
Hook                      | Status   | Last fire / note
--------------------------|----------|----------------------------------
session-start.sh          | OK       | active.md present
pre-compact.sh            | STALE    | last compaction 45 days ago
log-agent.sh              | OK       | last agent invoke 2 days ago
log-skill.sh              | OK       | last skill invoke today
claude-checkpoint.sh      | BROKEN   | shim target ~/.claude/hooks/claude-checkpoint.sh missing
validate-bash.sh          | OK       | smoke test passed
session-stop.sh           | OK       | last session end 1 day ago
```

Any row marked BROKEN or STALE → recommend a fix. Known-good fix patterns:
- Hook reads `$TOOL_INPUT` / `$CLAUDE_TOOL_INPUT` (undocumented) → port to stdin + `jq`, with a grep
  fallback when `jq` is absent.
- Hook produces no output for valid input → check `set -e` + early-exit conditions.
- Hook's stderr is swallowed → PostToolUse stderr reaches the user via Claude Code; use `>&2` explicitly.
- Shim with a missing target → install the target, or wire the full variant from `.claude/hooks/optional/`.

## Rules

- **Don't modify settings.json.** Report only; the fix is a separate, confirmed change.
- **Gate on file existence.** If `settings.json` or the log dir doesn't exist, explain and exit.
- **Be honest about "silent but running".** A SessionStart hook runs every session but may leave no
  persistent trace; flag it "runs but unverifiable", not "silent".
- **STALE ≠ broken.** `pre-compact.sh` only fires when context actually compacts; that may just not
  have happened recently. Use judgment, and say whether a status is measured (by which evidence) or
  inferred.
- Defensive by nature: run it after any hook edit or addition, or during an infrastructure audit.
