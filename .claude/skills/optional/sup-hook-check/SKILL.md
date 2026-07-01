---
name: sup-hook-check
description: "Use to verify that Claude Code hooks configured in .claude/settings.json are actually firing, e.g. when a hook is edited/added or as a periodic infra check. Reports any hook that looks silent or broken."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/sup-hook-check`:

## Purpose

Silent hooks are the worst kind of failure — they look wired in `.claude/settings.json` but never fire
(e.g. wrong env var name, stdin not consumed, script exits early). This skill catches that class of bug
by verifying the scripts exist, looking for evidence of recent fires, and smoke-testing the ones that
leave no passive trace.

## Phase 1: Enumerate configured hooks

Read `.claude/settings.json` and list every hook registered under the top-level `hooks` key. For each,
record: event (`SessionStart`, `PreCompact`, `Stop`, `SubagentStop`, `PreToolUse`, `PostToolUse`,
`UserPromptSubmit`), matcher, command, and timeout.

If the file is missing or has no hooks, report and exit.

## Phase 2: Verify the scripts exist

For each hook command (e.g. `bash .claude/hooks/session-start.sh`):
- Does the script file exist?
- Is it executable?
- Does the shebang match the command prefix (`bash` vs `zsh`)?

Report missing or non-executable scripts immediately.

## Phase 3: Check fire evidence

Each hook leaves a different footprint. Map each configured hook to its evidence and check the most
recent entry (adjust the log paths to this project's hooks):

| Hook (typical) | Evidence of firing |
|---|---|
| `session-start.sh` | `production/session-state/active.md` exists, or session-logs show session-start echoes |
| `pre-compact.sh` | recent line in `production/session-logs/compaction-log.txt` |
| `session-stop.sh` | recent `## Session End:` header in `production/session-logs/session-log.md` |
| `log-agent.sh` (SubagentStop) | recent line in `production/session-logs/agent-audit.log` |
| a checkpoint/backup hook | recent backups under its store |
| a validate-* PreToolUse hook | no passive log — see Phase 4 |
| a notify PostToolUse hook | no passive log — see Phase 4 |

For log-backed hooks, compute "days since last fire":

```bash
[ -f production/session-logs/compaction-log.txt ] && tail -1 production/session-logs/compaction-log.txt
[ -f production/session-logs/session-log.md ] && grep -m1 "Session End:" production/session-logs/session-log.md
[ -f production/session-logs/agent-audit.log ] && tail -1 production/session-logs/agent-audit.log
```

Anything > 30 days stale → flag as suspect (but see Notes — stale ≠ broken).

## Phase 4: Live smoke-test the silent-risk hooks

For hooks that leave no passive footprint, pipe a fake tool-input JSON on stdin and verify they produce
the expected stdout/stderr. Adapt the payloads to this project's actual hooks; the pattern:

```bash
# A validate-bash-style hook: should warn on a matched command, be silent otherwise
echo '{"tool_input":{"command":"git commit -m test"}}' | bash .claude/hooks/<validate-bash>.sh 2>&1
echo '{"tool_input":{"command":"ls"}}'                 | bash .claude/hooks/<validate-bash>.sh 2>&1  # expect silent

# A validate-write-style hook: should fire for a matched file, silent otherwise
echo '{"tool_input":{"file_path":"src/example.ext"}}'  | bash .claude/hooks/<validate-write>.sh 2>&1

# A notify hook: silent for non-matching commands, fires on the configured build/test command
echo '{"tool_input":{"command":"ls"}}'                                       | bash .claude/hooks/<notify>.sh 2>&1
echo '{"tool_input":{"command":"[BUILD_COMMAND]"},"tool_response":{"exit_code":0}}' | bash .claude/hooks/<notify>.sh 2>&1
```

If any of these produces empty output when it shouldn't → that hook is broken.

## Phase 5: Report

```
Hook                      | Status   | Last fire / note
--------------------------|----------|----------------------------------
session-start.sh          | OK       | active.md present
pre-compact.sh            | STALE    | last compaction 45 days ago
log-agent.sh              | OK       | last agent invoke 2 days ago
validate-bash.sh          | OK       | smoke test passed
notify.sh                 | OK       | smoke test silent on non-matching cmd
session-stop.sh           | OK       | last session end 1 day ago
```

Any row marked BROKEN or STALE → recommend a fix. Known-good fix patterns:
- Hook reads `$TOOL_INPUT` / `$CLAUDE_TOOL_INPUT` (undocumented) → port to stdin + `jq`.
- Hook produces no output for valid input → check `set -e` + early-exit conditions.
- Hook's stderr is swallowed → PostToolUse stderr reaches the user via Claude Code; use `>&2` explicitly.

## Rules

- **Don't modify settings.json.** Report only.
- **Gate on file existence.** If `settings.json` or the log dir doesn't exist, explain and exit.
- **Be honest about "silent but running".** A SessionStart hook runs every session but leaves no
  persistent trace — flag it "runs but unverifiable", not "silent".
- **STALE ≠ broken.** A `pre-compact.sh` only fires when context actually compacts; that may just not
  have happened recently. Use judgment.
- Defensive by nature — run it monthly, or any time a hook is edited/added.
