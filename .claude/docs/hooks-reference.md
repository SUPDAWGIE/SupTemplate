# Hooks reference

Hooks are configured in `.claude/settings.json` and fire automatically at specific lifecycle events in Claude Code.

---

## Shipped hooks

| Hook | Event | Trigger | Action |
|---|---|---|---|
| `session-start.sh` | `SessionStart` | Session begins | Prints git context, code health, previews active session state, bootstraps the state file if missing |
| `pre-compact.sh` | `PreCompact` | Context compression | Dumps session state, modified files, WIP docs, recovery instructions into the conversation |
| `session-stop.sh` | `Stop` | Claude turn ends | Archives active.md to session log, records recent git activity |
| `log-agent.sh` | `SubagentStop` | Subagent finishes | Audit trail of subagent invocations with timestamps |
| `validate-commit.sh` | `PreToolUse` (Bash) | `git commit` commands | OPT-IN. Warns on BOM in staged files, possible secrets, build reminder |
| `validate-push.sh` | `PreToolUse` (Bash) | `git push` commands | OPT-IN. Warns on pushes to protected branches |
| `claude-shadow-commit.sh` | `PostToolUse` (Edit / MultiEdit / Write) | Any Claude edit | OPT-IN. Auto-commits Claude-authored edits to `refs/heads/claude-shadow` for per-edit review |

Opt-in hooks live under `.claude/hooks/optional/` and are not referenced from `settings.json` by default. Enable them via `extras/` walkthroughs.

---

## Event reference

### `SessionStart`
Fires when a new Claude Code session starts. No stdin; stdout is shown to Claude as context.

### `SessionEnd` vs `Stop`
- `Stop` fires at the end of each Claude turn (every model reply).
- `SessionEnd` fires when the CLI session closes.

The shipped `session-stop.sh` is wired to `Stop` in `settings.json` — archival happens after every turn. If you prefer archival only on session close, rewire it to `SessionEnd`.

### `PreCompact`
Fires before Claude compacts context. No stdin. Output is injected just before the compaction summary is written, so it survives compaction.

### `PreToolUse`
Fires before a tool runs. Receives JSON on stdin. Can **block** (exit 2) or allow (exit 0).

```json
{
  "tool_name": "Bash",
  "tool_input": {
    "command": "git commit -m '...'"
  }
}
```

Use `matcher` in `settings.json` to scope which tool invocations trigger:
- `"matcher": "Bash"` — all bash
- `"matcher": "Bash(git commit:*)"` — only git commit

### `PostToolUse`
Fires after a tool runs. Receives JSON on stdin. **Cannot block** — exit code ignored. Stderr shown to Claude as warnings.

```json
{
  "tool_name": "Write",
  "tool_input": { "file_path": "src/foo.ts", "content": "..." },
  "tool_output": "File written successfully"
}
```

### `SubagentStop`
Fires when a Task-tool subagent completes. Receives JSON on stdin. Cannot block.

```json
{
  "subagent_type": "software-architect",
  "status": "completed"
}
```

Note: the older `SubagentStart` event name does **not** exist. Use `SubagentStop` (after-the-fact logging) or `PreToolUse` with `matcher: "Task"` (before-the-fact logging) depending on intent.

### `UserPromptSubmit`
Fires when the user sends a prompt. Receives JSON on stdin. Cannot block, but output can be injected into the prompt. Useful for auto-adding context like current branch or open PR.

Not wired by default. Add to `settings.json` if you want it.

### `Notification`
Fires on system notifications (tool rejection, idle timeout). Rarely used by projects.

---

## Exit codes

| Exit code | Meaning | Events |
|---|---|---|
| 0 | Allow / success | All |
| 2 | Block (stderr shown to Claude) | `PreToolUse` only |
| Other | Treated as error; tool proceeds | All |

---

## Adding a new hook

1. Create the script in `.claude/hooks/`
2. Register in `.claude/settings.json` under the appropriate event
3. Set a reasonable `timeout` (5-15 seconds)
4. Use `set +e` so a script error doesn't break the session
5. Parse stdin JSON with `jq` if available, fall back to `grep -oE`
6. On Windows Git Bash: use `grep -E` (BRE/ERE), not `grep -P` (Perl regex unavailable)
7. Test cross-platform: Git Bash (Windows), bash 3.2 (macOS default), bash 5+ (Linux). Avoid `date -Iseconds` (GNU-only); use `date -u +"%Y-%m-%dT%H:%M:%SZ"`.

---

## File locations

- Hook scripts: `.claude/hooks/` (always-on) and `.claude/hooks/optional/` (opt-in)
- Configuration: `.claude/settings.json`
- Session logs: `production/session-logs/`
- Session state: `production/session-state/active.md`
- Agent audit log: `production/session-logs/agent-audit.log`
