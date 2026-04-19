#!/usr/bin/env bash
# pre-compact.sh — Runs before Claude Code compacts context.
# Dumps critical state into the conversation so it survives summarization.

set +e

echo "=== SESSION STATE BEFORE COMPACTION ==="
echo "Timestamp: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"

STATE_FILE="production/session-state/active.md"
if [ -f "$STATE_FILE" ]; then
    echo ""
    echo "## Active Session State (from $STATE_FILE)"
    STATE_LINES=$(wc -l < "$STATE_FILE" 2>/dev/null | tr -d ' ')
    if [ "$STATE_LINES" -gt 100 ] 2>/dev/null; then
        head -n 100 "$STATE_FILE"
        echo "... (truncated — $STATE_LINES total lines, showing first 100)"
    else
        cat "$STATE_FILE"
    fi
else
    echo ""
    echo "## No active session state file found."
    echo "Consider maintaining production/session-state/active.md for better recovery."
fi

echo ""
echo "## Files Modified (git working tree)"

CHANGED=$(git diff --name-only 2>/dev/null)
STAGED=$(git diff --staged --name-only 2>/dev/null)
UNTRACKED=$(git ls-files --others --exclude-standard 2>/dev/null | head -20)

if [ -n "$CHANGED" ]; then
    echo "Unstaged changes:"
    echo "$CHANGED" | while read -r f; do echo "  - $f"; done
fi
if [ -n "$STAGED" ]; then
    echo "Staged changes:"
    echo "$STAGED" | while read -r f; do echo "  - $f"; done
fi
if [ -n "$UNTRACKED" ]; then
    echo "New untracked files:"
    echo "$UNTRACKED" | while read -r f; do echo "  - $f"; done
fi
if [ -z "$CHANGED" ] && [ -z "$STAGED" ] && [ -z "$UNTRACKED" ]; then
    echo "  (no uncommitted changes)"
fi

echo ""
echo "## Feature Docs — Work In Progress"

WIP_FOUND=false
if [ -d "wiki/features" ]; then
    for f in wiki/features/*/; do
        [ -d "$f" ] || continue
        INCOMPLETE=$(grep -rl -E "TODO|WIP|PLACEHOLDER|\[ \]" "$f" 2>/dev/null | head -5)
        if [ -n "$INCOMPLETE" ]; then
            WIP_FOUND=true
            echo "  $f:"
            echo "$INCOMPLETE" | while read -r line; do echo "    $line"; done
        fi
    done
fi

if [ "$WIP_FOUND" = false ]; then
    echo "  (no WIP markers found in feature docs)"
fi

SESSION_LOG_DIR="production/session-logs"
mkdir -p "$SESSION_LOG_DIR" 2>/dev/null
echo "Context compaction at $(date -u +"%Y-%m-%dT%H:%M:%SZ")" >> "$SESSION_LOG_DIR/compaction-log.txt" 2>/dev/null

echo ""
echo "## Recovery Instructions"
echo "After compaction, read $STATE_FILE to recover full working context."
echo "Then read any files listed above that are being actively worked on."
[ -f "wiki/index.md" ] && echo "Wiki catalog: wiki/index.md  |  Session hot cache: wiki/hot.md"
echo "=== END SESSION STATE ==="

exit 0
