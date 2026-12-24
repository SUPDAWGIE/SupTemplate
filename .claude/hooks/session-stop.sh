#!/usr/bin/env bash
# session-stop.sh — Runs when Claude Code session ends (Stop event).
# Archives active.md snapshot and git activity to production/session-logs/session-log.md.

set +e

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
SESSION_LOG_DIR="production/session-logs"
SESSION_LOG="$SESSION_LOG_DIR/session-log.md"
STATE_FILE="production/session-state/active.md"

# Optional filter for high-churn paths that bloat session logs without value.
# Default: empty (no filter). Projects with generated file churn (e.g. UE5
# __ExternalActors__ / __ExternalObjects__, per-commit vendored dependency
# lockfiles, large Terraform state, etc.) set the NOISE_RE env var (e.g. in
# settings.json "env") or edit the default here.
#   Example: NOISE_RE='__ExternalActors__|__ExternalObjects__'
NOISE_RE="${NOISE_RE:-}"
# Rotation threshold for session-log.md (bytes). Default 1 MB; tighten via env.
ROTATE_BYTES="${SESSION_LOG_ROTATE_BYTES:-$((1 * 1024 * 1024))}"

mkdir -p "$SESSION_LOG_DIR" 2>/dev/null

# --- Rotate log if it's grown too large ---
# Keeps grep / shadow-commit fast. Archives are named session-log.YYYY-MM.md
# so a month's worth of sessions ends up in the same archive (append mode).
if [ -f "$SESSION_LOG" ]; then
    LOG_SIZE=$(wc -c < "$SESSION_LOG" 2>/dev/null | tr -d ' ')
    if [ "${LOG_SIZE:-0}" -gt "$ROTATE_BYTES" ] 2>/dev/null; then
        ARCHIVE_MONTH=$(date '+%Y-%m')
        ARCHIVE_PATH="$SESSION_LOG_DIR/session-log.$ARCHIVE_MONTH.md"
        cat "$SESSION_LOG" >> "$ARCHIVE_PATH" 2>/dev/null
        : > "$SESSION_LOG"
        echo "[session-stop] Rotated session-log.md ($LOG_SIZE bytes) into $ARCHIVE_PATH"
    fi
fi

# --- Filter helper: summarize a file list, optionally hiding noise paths ---
# Writes to stdout. Shows count of hidden noise + the first 20 signal paths.
# Note: `grep -c` always prints a count and is allowed to exit 1 on zero matches.
# Never chain `|| echo 0` — it appends a second "0" and breaks arithmetic.
summarize_filelist() {
    local paths="$1"
    [ -z "$paths" ] && return

    local total noise signal signal_count
    total=$(echo "$paths" | wc -l | tr -d ' ')
    if [ -n "$NOISE_RE" ]; then
        noise=$(echo "$paths" | grep -cE "$NOISE_RE")
        noise=${noise:-0}
        signal=$(echo "$paths" | grep -vE "$NOISE_RE")
    else
        noise=0
        signal="$paths"
    fi
    if [ -z "$signal" ]; then
        signal_count=0
    else
        signal_count=$(echo "$signal" | wc -l | tr -d ' ')
    fi

    if [ "$noise" -gt 0 ]; then
        echo "_($total total, $noise high-churn paths hidden)_"
    fi
    if [ "$signal_count" -gt 0 ]; then
        echo "$signal" | head -n 20
        if [ "$signal_count" -gt 20 ]; then
            echo "... ($((signal_count - 20)) more)"
        fi
    fi
}

# --- Idempotency: skip the archive if this session ID was already archived ---
# Stop fires per turn, not per session. Without this guard session-log.md accumulates
# duplicate "## Session End:" blocks seconds apart. The session ID arrives on stdin (hook
# payload); with no usable ID, fall back to a 60-second debounce. jq is optional: a
# grep/sed fallback parses the ID on machines without it (common on Windows Git Bash).
# The active.md cap below still runs on every turn, so a duplicate Stop only skips the log.
SESSION_ID=""
if [ ! -t 0 ]; then
    INPUT=$(cat 2>/dev/null)
    if [ -n "$INPUT" ]; then
        if command -v jq >/dev/null 2>&1; then
            SESSION_ID=$(echo "$INPUT" | jq -r '.session_id // empty' 2>/dev/null)
        fi
        if [ -z "$SESSION_ID" ]; then
            SESSION_ID=$(echo "$INPUT" | grep -oE '"session_id"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed -E 's/^[^:]*:[[:space:]]*"//;s/"$//')
        fi
    fi
fi
LAST_SESSION_FILE="$SESSION_LOG_DIR/.last-stop-session-id"
LAST_STOP_FILE="$SESSION_LOG_DIR/.last-stop-timestamp"
DUPLICATE_STOP=0

if [ -n "$SESSION_ID" ]; then
    if [ "$(cat "$LAST_SESSION_FILE" 2>/dev/null)" = "$SESSION_ID" ]; then
        DUPLICATE_STOP=1
    else
        echo "$SESSION_ID" > "$LAST_SESSION_FILE" 2>/dev/null
    fi
else
    NOW_EPOCH=$(date +%s)
    LAST_EPOCH=$(cat "$LAST_STOP_FILE" 2>/dev/null || echo 0)
    if [ "$((NOW_EPOCH - ${LAST_EPOCH:-0}))" -lt 60 ] 2>/dev/null; then
        DUPLICATE_STOP=1
    else
        echo "$NOW_EPOCH" > "$LAST_STOP_FILE" 2>/dev/null
    fi
fi

if [ "$DUPLICATE_STOP" = "1" ]; then
    # Already archived this session: only keep active.md bounded, then leave.
    bash .claude/hooks/trim-active-state.sh 2>/dev/null
    exit 0
fi

# --- Archive active session state ---
if [ -f "$STATE_FILE" ]; then
    {
        echo "## Session End: $TIMESTAMP"
        echo ""
        echo "### Session State (archived from active.md)"
        cat "$STATE_FILE"
        echo ""
    } >> "$SESSION_LOG" 2>/dev/null

    # Don't delete active.md — user may want to resume
    echo "[session-stop] Archived session state to $SESSION_LOG"
fi

# --- Per-turn safety net: cap active.md ---
# Stop fires per-turn, so this bounds a long marathon session too — active.md can't balloon
# before the next SessionStart trims it. Shared with session-start.sh (single source of
# truth). The full pre-trim content is already in the session-log above and is archived
# again losslessly by the trim. See trim-active-state.sh.
bash .claude/hooks/trim-active-state.sh 2>/dev/null

# --- Record git activity ---
# Read-only git that never takes .git/index.lock: this hook is killed at its timeout, and a git
# killed while it holds the lock leaves a stale 0-byte index.lock that blocks every commit.
# `git diff` refreshes the index through that lock even under GIT_OPTIONAL_LOCKS, and with
# diff.autoRefreshIndex=false it lists stat-only changes, so the worktree list comes from a
# lock-free `status` (second column) instead.
git_ro() { git --no-optional-locks -c diff.autoRefreshIndex=false "$@"; }
RECENT_COMMITS=$(git_ro log --oneline --since="8 hours ago" 2>/dev/null)
MODIFIED_FILES=$(git_ro status --porcelain --untracked-files=no 2>/dev/null | awk 'substr($0,2,1) != " " { p = substr($0,4); gsub(/^"|"$/, "", p); print p }')
STAGED_FILES=$(git_ro diff --staged --name-only 2>/dev/null)

if [ -n "$RECENT_COMMITS" ] || [ -n "$MODIFIED_FILES" ] || [ -n "$STAGED_FILES" ]; then
    {
        if ! grep -q "Session End: $TIMESTAMP" "$SESSION_LOG" 2>/dev/null; then
            echo "## Session End: $TIMESTAMP"
            echo ""
        fi
        if [ -n "$RECENT_COMMITS" ]; then
            echo "### Commits (last 8 hours)"
            echo "$RECENT_COMMITS"
            echo ""
        fi
        if [ -n "$STAGED_FILES" ]; then
            echo "### Staged (uncommitted)"
            summarize_filelist "$STAGED_FILES"
            echo ""
        fi
        if [ -n "$MODIFIED_FILES" ]; then
            echo "### Modified (unstaged)"
            summarize_filelist "$MODIFIED_FILES"
            echo ""
        fi
        echo "---"
        echo ""
    } >> "$SESSION_LOG" 2>/dev/null
fi

echo "[session-stop] Session ended at $TIMESTAMP"

exit 0
