# Hooks reference

Hooks are configured in `.claude/settings.json` and fire automatically at specific lifecycle events in Claude Code.

---

## Shipped hooks

### Always-on (wired by default)

| Hook | Event | Trigger | Action |
|---|---|---|---|
| `session-start.sh` | `SessionStart` | Session begins | Prints git context, code health, previews active session state, bootstraps the state file if missing |
| `pre-compact.sh` | `PreCompact` | Context compression | Dumps session state, modified files (with optional noise filter), WIP docs, recovery instructions into the conversation |
| `session-stop.sh` | `Stop` | Claude turn ends | Archives active.md to session log, records recent git activity, rotates `session-log.md` at 1 MB |
| `log-agent.sh` | `SubagentStop` | Subagent finishes | Audit trail of subagent invocations with timestamps; rotates `agent-audit.log` at 1 MB |

### Opt-in (not wired; enable via `extras/`)

| Hook | Event | Trigger | Action |
|---|---|---|---|
| `validate-bash.sh` | `PreToolUse` (Bash) | `git commit` / `git push` | Consolidated validator. Warns on possible secrets and build reminder for commit; warns on push to protected branches. Replaces `validate-commit.sh` + `validate-push.sh` (one bash / jq startup instead of two) |
| `claude-shadow-commit.sh` | `PostToolUse` (Edit / MultiEdit / Write) | Any Claude edit | Auto-commits Claude-authored edits to `refs/heads/claude-shadow` for per-edit review. Early-exits on files outside `TRACKED_EXTS` (default `.md`). Targeted `git add -- <file>` for the fast path, full allowlist walk only as fallback. Pulls `Feature:` from active.md STATUS block for commit subject |
| `notify-build-done.sh` | `PostToolUse` (Bash) | Configured build / test commands complete | Windows desktop toast on completion. Default matches nothing (no-op) — set `BUILD_COMMANDS` env var or edit the regex at the top of the script. Windows-only (no-ops on Linux / macOS) |
| `claude-checkpoint.sh` | `PreToolUse` (Edit / MultiEdit / Write) | Any Claude edit | Writes file-history snapshots in the format used by Claude Desktop / IDE plugins so external review tools (e.g. the panfotis/claude-changes VS Code extension) show CLI-launched edits. Backups go to `~/.claude/file-history/<sid>/<sha256-first-16>@v<n>`; one `file-history-snapshot` JSONL line is appended to the active session transcript. Without this hook the data exists only for IDE-plugin sessions, not standalone CLI |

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
  "tool_response": { "exit_code": 0 }
}
```

For `Bash` PostToolUse, `tool_response.exit_code` is the process exit code (number, no quotes in the JSON).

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
5. Parse stdin JSON with `jq` if available, fall back to `grep -oE`. **Always add a grep/sed fallback** — jq is often unavailable on Windows Git Bash and silent-parse-failure is a known footgun (the fallback bug in `notify-build-done.sh` at the upstream project made every build toast say OK even on failures until it was fixed)
6. On Windows Git Bash: use `grep -E` (BRE/ERE), not `grep -P` (Perl regex unavailable)
7. Test cross-platform: Git Bash (Windows), bash 3.2 (macOS default), bash 5+ (Linux). Avoid `date -Iseconds` (GNU-only); use `date -u +"%Y-%m-%dT%H:%M:%SZ"`
8. **Early-exit expensive work.** If a PostToolUse hook does git operations, check `tool_input.file_path` extension first and skip if not applicable. `claude-shadow-commit.sh` saves ~3s/call doing this
9. **Prefer targeted operations over `-A`/`-a` walks.** Single-file `git add -- <path>` is ~20x faster than `git add -A <pathspec>` on a large repo
10. **Consolidate matchers** when possible. Two separate hooks on the same matcher (e.g. two PreToolUse scripts on Bash) each pay a bash startup; merge them into one script if they share the same stdin parse. `validate-bash.sh` merged `validate-commit.sh` + `validate-push.sh` to save ~220 ms per Bash tool call
11. **Log rotation.** Hooks that append to a file (`session-stop.sh`, `log-agent.sh`) check the file size up-front and roll over at 1 MB into a monthly archive (`$name.YYYY-MM.log`). Keeps grep / shadow-commit / statusline fast as the project ages

---

## File locations

- Hook scripts: `.claude/hooks/` (always-on) and `.claude/hooks/optional/` (opt-in)
- Configuration: `.claude/settings.json`
- Session logs: `production/session-logs/`
- Session state: `production/session-state/active.md`
- Agent audit log: `production/session-logs/agent-audit.log`
- Rotated archives: `production/session-logs/{session-log,agent-audit}.YYYY-MM.{md,log}`
