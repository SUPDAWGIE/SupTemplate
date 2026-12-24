# Hooks reference

Hooks are configured in `.claude/settings.json` and fire automatically at specific lifecycle events in Claude Code.

---

## Shipped hooks

### Always-on (wired in `settings.json` by default)

| Hook | Event | Trigger | Action |
|---|---|---|---|
| `session-start.sh` | `SessionStart` | Session begins | Trims active.md to a small checkpoint (trim-on-read), then prints git context, code health, a field-report backlog warning (`docs/feedback/2*.md` lacking `processed:`; threshold env knob `FEEDBACK_ROUND_THRESHOLD`, default 8), a skill-mirror drift warning (`.agents/skills` vs `.claude/skills`; report-only, silent when `.agents/skills` is absent), critical rules, previews active session state, bootstraps the state file if missing |
| `pre-compact.sh` | `PreCompact` | Context compression | Dumps session state, modified files (with optional noise filter, env `NOISE_RE`), WIP docs, recovery instructions into the conversation |
| `session-stop.sh` | `Stop` | Claude turn ends | Archives active.md to session log (once per session ID; 60 s debounce when stdin carries no ID), caps active.md at 24 KB (per-turn safety net, runs even on a duplicate Stop), records recent git activity, rotates `session-log.md` at 1 MB (env `SESSION_LOG_ROTATE_BYTES`). Optional churn filter via env `NOISE_RE` (default none) |
| `trim-active-state.sh` | (helper) | Called by `session-start.sh` + `session-stop.sh` | Caps `active.md` at 24 KB. On overflow, archives the full file losslessly to `production/session-logs/active-archive.YYYY-MM.md`, then rewrites active.md to its skeleton (STATUS block + the single newest `>>>` pointer + empty section headers). Fast-path no-op when the file is already small; `mkdir` mutex serializes parallel sessions |
| `log-agent.sh` | `SubagentStop` | Subagent finishes | Audit trail of subagent invocations with timestamps (identity parsed from top-level, `tool_input` or `params` keys, jq or grep fallback; raw payload kept in `agent-audit-raw.log` when it stays `unknown`); rotates `agent-audit.log` at 1 MB |
| `log-skill.sh` | `PreToolUse` (Skill) + `UserPromptSubmit` | Skill invoked / `/slash` typed | Skill-usage telemetry to `production/session-logs/skill-usage.log`; scopes to `[SKILL_PREFIX]` when set |
| `validate-bash.sh` | `PreToolUse` (`Bash\|PowerShell`) | Every shell command | Warns on a UTF-8 BOM in staged files, force-push, push to protected branches and a backslash escape in a python heredoc. Blocks three Windows shapes (see below). Warnings go to stderr (you) and `hookSpecificOutput.additionalContext` (the model). jq optional |
| `bat-crlf.sh` | `PostToolUse` (Edit / MultiEdit / Write) | A `.bat` / `.cmd` is written | Runs `scripts/bat_crlf_hook.py` to give the file CRLF line endings. Silent when no working Python is found |
| `validate-skill-prefix.sh` | `PostToolUse` (Edit / MultiEdit / Write) | A `SKILL.md` is written | Nudges when a skill `name:` lacks the `sup-` prefix (the default). No-ops when the prefix is set empty |
| `claude-checkpoint.sh` | `PreToolUse` (Edit / MultiEdit / Write) | Any Claude edit | Thin shim to `~/.claude/hooks/claude-checkpoint.sh` (file-history snapshots for external review tools); exits 0 if that canonical hook is absent |

`trim-active-state.sh` is a **helper**, not a wired event handler — it has no `settings.json`
entry. Both `session-start.sh` and `session-stop.sh` call it so the cap is enforced on every
session start (regardless of how the prior session died) and as a per-turn safety net during a
long session. It is the single source of truth for the active.md cap.

### Commands `validate-bash.sh` blocks (exit 2)

Each fails silently or damages history. None occurs in ordinary macOS/Linux use. Details:
[`windows-shell-traps.md`](./windows-shell-traps.md).

| Shape | Why |
|---|---|
| `cmd //c` with a bare `.bat` / `.cmd` name | cmd may not search the current folder; nothing runs and a pipe hides the exit 1 |
| A multi-line `-c` script through a `.cmd` / `.bat` wrapper | cmd stops at the first newline and exits 0 |
| `... \| git commit -F -` from the PowerShell tool | PowerShell 5.1 adds a BOM and CRLF to the message |

The first two checks ignore everything after the first `<<`, so a heredoc that quotes a shape passes.
Quoted text elsewhere does not: `git commit -m "... cmd //c build.bat ..."` is blocked. Put such a message
in a heredoc or a file.

### Git inside hooks

A hook is killed at its timeout, and a git killed while it holds `.git/index.lock` leaves a stale
lock that blocks every commit. `session-stop.sh` and `pre-compact.sh` read git through `git_ro`
(`--no-optional-locks`, and `status` instead of `git diff` for the worktree list);
`validate-bash.sh` passes `--no-optional-locks`. For a lock that is already stale, use
`python scripts/git_index_lock.py clear-if-stale`.

### Opt-in (NOT wired; live under `.claude/hooks/optional/`)

| Hook | Event | Trigger | Action |
|---|---|---|---|
| `claude-shadow-commit.sh` | `PostToolUse` (Edit / MultiEdit / Write) | Any Claude edit | Auto-commits Claude-authored edits to `refs/heads/claude-shadow` for per-edit review. Enable via `extras/shadow-branch.md` |
| `notify-build-done.sh` | `PostToolUse` (Bash) | Configured build / test commands complete | Windows desktop toast on completion. Default matches nothing (no-op); set `BUILD_COMMANDS` or edit the regex. Windows-only |

`optional/` also carries a full-fat `claude-checkpoint.sh`, and a `validate-bash.sh` that adds a secret scan of the staged diff. Wire that second one beside the default, not instead of it: it has none of the default's blocking checks. Enable any opt-in hook by wiring it into `settings.json` (the `extras/` walkthroughs do this for you).

### Hook env knobs

Set in `settings.json` `"env"` (project-wide) or the shell (per user). Every default is a safe no-op.

| Knob | Hook | Default | Effect |
|---|---|---|---|
| `FEEDBACK_ROUND_THRESHOLD` | `session-start.sh` | `8` | Unprocessed `docs/feedback/2*.md` count at which the banner switches to a WARN |
| `NOISE_RE` | `session-stop.sh`, `pre-compact.sh` | empty | ERE of high-churn paths to hide from file lists |
| `SESSION_LOG_ROTATE_BYTES` | `session-stop.sh` | `1048576` | Size at which `session-log.md` rolls into a monthly archive |
| `BUILD_COMMANDS` | `optional/notify-build-done.sh` | `^$` | ERE of commands that trigger a toast |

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
5. Parse stdin JSON with `jq` if available, fall back to `grep -oE` (a value holding quotes or newlines needs a real decoder; see `decode_command` in `validate-bash.sh`). **Always add a grep/sed fallback** — jq is often unavailable on Windows Git Bash and silent-parse-failure is a known footgun (the fallback bug in `notify-build-done.sh` at the upstream project made every build toast say OK even on failures until it was fixed)
6. On Windows Git Bash: use `grep -E` (BRE/ERE), not `grep -P` (Perl regex unavailable)
7. Test cross-platform: Git Bash (Windows), bash 3.2 (macOS default), bash 5+ (Linux). Avoid `date -Iseconds` (GNU-only); use `date -u +"%Y-%m-%dT%H:%M:%SZ"`
8. **Early-exit expensive work.** If a PostToolUse hook does git operations, check `tool_input.file_path` extension first and skip if not applicable. `claude-shadow-commit.sh` saves ~3s/call doing this
9. **Prefer targeted operations over `-A`/`-a` walks.** Single-file `git add -- <path>` is ~20x faster than `git add -A <pathspec>` on a large repo
10. **Consolidate matchers** when possible. Two separate hooks on the same matcher (e.g. two PreToolUse scripts on Bash) each pay a bash startup; merge them into one script if they share the same stdin parse. `validate-bash.sh` merged `validate-commit.sh` + `validate-push.sh` to save ~220 ms per Bash tool call
11. **Per-turn hooks must be idempotent.** `Stop` fires every turn, not once per session. `session-stop.sh` dedupes on `session_id` (60 s debounce fallback) so the session log does not collect duplicate blocks, while cheap bounding work (the active.md cap) still runs each turn
12. **Log rotation.** Hooks that append to a file (`session-stop.sh`, `log-agent.sh`) check the file size up-front and roll over at 1 MB into a monthly archive (`$name.YYYY-MM.log`). Keeps grep / shadow-commit / statusline fast as the project ages

---

## File locations

- Hook scripts: `.claude/hooks/` (always-on) and `.claude/hooks/optional/` (opt-in)
- Configuration: `.claude/settings.json`
- Session logs: `production/session-logs/`
- Session state: `production/session-state/active.md`
- Agent audit log: `production/session-logs/agent-audit.log`
- Rotated archives: `production/session-logs/{session-log,agent-audit}.YYYY-MM.{md,log}`
