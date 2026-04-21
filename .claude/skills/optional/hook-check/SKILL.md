---
name: hook-check
description: "Verify that Claude Code hooks configured in .claude/settings.json are actually firing. Reports silent hooks."
argument-hint: ""
allowed-tools: Read, Grep, Glob, Bash
---

When invoked as `/hook-check`:

## Phase 1: Read configured hooks

Parse `.claude/settings.json` and extract every hook registered under the `hooks` top-level key. Record:

- Event (`SessionStart`, `PreCompact`, `Stop`, `SubagentStop`, `PreToolUse`, `PostToolUse`, `UserPromptSubmit`)
- Matcher
- Command
- Timeout

If the file is missing or has no hooks configured, report and exit.

## Phase 2: Verify the scripts exist

For each hook command (e.g. `bash .claude/hooks/session-start.sh`):

- Does the script file exist?
- Is it executable (`chmod +x` on the file)?
- Does the shebang match the command prefix (e.g. `bash` vs `zsh`)?

Report missing or non-executable scripts immediately.

## Phase 3: Scan for fire evidence

Each hook is expected to leave some trace:

| Hook | Expected evidence |
|---|---|
| `session-start.sh` | Stdout to the session (can't verify retrospectively — check `production/session-logs/` if session-stop also wrote) |
| `pre-compact.sh` | Line in `production/session-logs/compaction-log.txt` |
| `session-stop.sh` | Entry in `production/session-logs/session-log.md` |
| `log-agent.sh` (SubagentStop) | Line in `production/session-logs/agent-audit.log` |
| `validate-bash.sh` | Stderr during git commit / git push (no persistent log) |
| `notify-build-done.sh` | Desktop toast when configured build/test command completes |
| `claude-shadow-commit.sh` | Commit on `refs/heads/claude-shadow` |

For each hook with persistent evidence, check the most recent entry:

```bash
# Compaction
[ -f production/session-logs/compaction-log.txt ] && tail -1 production/session-logs/compaction-log.txt

# Session stop
[ -f production/session-logs/session-log.md ] && grep -m1 "Session End:" production/session-logs/session-log.md

# Agent audit
[ -f production/session-logs/agent-audit.log ] && tail -1 production/session-logs/agent-audit.log

# Shadow
git log refs/heads/claude-shadow --oneline -1 2>/dev/null
```

## Phase 4: Report

```
Hook Check — <timestamp>

Configured hooks: <N>

Hook Status Table:
| Hook | Script OK? | Last fire | Health |
|---|---|---|---|
| session-start.sh | ✓ | (no persistent log — runs every session) | OK |
| pre-compact.sh | ✓ | 2026-04-17T23:42:11Z | OK |
| session-stop.sh | ✗ missing script | — | BROKEN |
| log-agent.sh | ✓ | 2026-04-18T08:11:02Z | OK |
| ... |

Silent hooks (>30 days since last evidence): <list>
Broken hooks: <list>
```

## Phase 5: Recommendations

- For broken hooks: re-create the script or remove the registration
- For silent hooks: trigger them manually if possible, or mark in `production/session-logs/hook-review.md` for follow-up

---

## Rules

- **Don't modify settings.json.** Report only
- **Gate on file existence.** If `settings.json` or `production/session-logs/` doesn't exist, explain and exit
- **Don't assume the shadow hook is enabled.** Skip if not configured, don't error
- **Be honest about "silent but running".** `session-start.sh` runs every session but leaves no persistent trace; flag as "runs but unverifiable" not "silent"
