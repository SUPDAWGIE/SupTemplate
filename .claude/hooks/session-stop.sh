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
# lockfiles, large Terraform state, etc.) can override by editing this regex.
#   Example: NOISE_RE='__ExternalActors__|__ExternalObjects__'
NOISE_RE=''
ROTATE_BYTES=$((1 * 1024 * 1024))  # 1 MB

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
RECENT_COMMITS=$(git log --oneline --since="8 hours ago" 2>/dev/null)
MODIFIED_FILES=$(git diff --name-only 2>/dev/null)
STAGED_FILES=$(git diff --staged --name-only 2>/dev/null)

if [ -n "$RECENT_COMMITS" ] || [ -n "$MODIFIED_FILES" ] || [ -n "$STAGED_FILES" ]; then
    {
        if [ -z "$(grep -c "Session End: $TIMESTAMP" "$SESSION_LOG" 2>/dev/null)" ]; then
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
