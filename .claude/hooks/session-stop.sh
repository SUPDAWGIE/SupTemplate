#!/usr/bin/env bash
# session-stop.sh — Runs when Claude Code session ends (Stop event).
# Archives active.md snapshot and git activity to production/session-logs/session-log.md.

set +e

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
SESSION_LOG_DIR="production/session-logs"
STATE_FILE="production/session-state/active.md"

mkdir -p "$SESSION_LOG_DIR" 2>/dev/null

if [ -f "$STATE_FILE" ]; then
    {
        echo "## Session End: $TIMESTAMP"
        echo ""
        echo "### Session State (archived from active.md)"
        cat "$STATE_FILE"
        echo ""
    } >> "$SESSION_LOG_DIR/session-log.md" 2>/dev/null

    echo "[session-stop] Archived session state to $SESSION_LOG_DIR/session-log.md"
fi

RECENT_COMMITS=$(git log --oneline --since="8 hours ago" 2>/dev/null)
MODIFIED_FILES=$(git diff --name-only 2>/dev/null)
STAGED_FILES=$(git diff --staged --name-only 2>/dev/null)

if [ -n "$RECENT_COMMITS" ] || [ -n "$MODIFIED_FILES" ] || [ -n "$STAGED_FILES" ]; then
    {
        if [ -n "$RECENT_COMMITS" ]; then
            echo "### Commits (last 8 hours)"
            echo "$RECENT_COMMITS"
            echo ""
        fi
        if [ -n "$STAGED_FILES" ]; then
            echo "### Staged (uncommitted)"
            echo "$STAGED_FILES"
            echo ""
        fi
        if [ -n "$MODIFIED_FILES" ]; then
            echo "### Modified (unstaged)"
            echo "$MODIFIED_FILES"
            echo ""
        fi
        echo "---"
        echo ""
    } >> "$SESSION_LOG_DIR/session-log.md" 2>/dev/null
fi

echo "[session-stop] Session ended at $TIMESTAMP"

exit 0
