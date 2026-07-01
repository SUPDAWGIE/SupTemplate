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

# --- Files modified this session ---
# Optional filter for high-churn paths that bloat the compaction dump without
# value. Default: a harmless placeholder that matches nothing real. Projects
# with generated file churn (e.g. lockfiles, build/ output, Terraform state,
# node_modules) can override by editing this regex.
#   Example: NOISE_RE='package-lock\.yaml|/build/|\.tfstate|node_modules/'
echo ""
echo "## Files Modified (git working tree)"

NOISE_RE='__NOISE_PLACEHOLDER_NEVER_MATCHES__'
MAX_LIST=20

summarize_filelist() {
    local label="$1"
    local paths="$2"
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
        echo "$label ($total total, $noise high-churn paths hidden):"
    else
        echo "$label ($total):"
    fi
    if [ "$signal_count" -gt 0 ]; then
        echo "$signal" | head -n "$MAX_LIST" | while read -r f; do echo "  - $f"; done
        if [ "$signal_count" -gt "$MAX_LIST" ]; then
            echo "  ... ($((signal_count - MAX_LIST)) more)"
        fi
    fi
}

CHANGED=$(git diff --name-only 2>/dev/null)
STAGED=$(git diff --staged --name-only 2>/dev/null)
UNTRACKED=$(git ls-files --others --exclude-standard 2>/dev/null | head -n "$MAX_LIST")

if [ -n "$CHANGED" ]; then summarize_filelist "Unstaged changes" "$CHANGED"; fi
if [ -n "$STAGED" ]; then summarize_filelist "Staged changes" "$STAGED"; fi
if [ -n "$UNTRACKED" ]; then summarize_filelist "New untracked files" "$UNTRACKED"; fi
if [ -z "$CHANGED" ] && [ -z "$STAGED" ] && [ -z "$UNTRACKED" ]; then
    echo "  (no uncommitted changes)"
fi

echo ""
echo "## Task Docs — Work In Progress"

WIP_FOUND=false
if [ -d "docs/tasks" ]; then
    for f in docs/tasks/*/; do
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
    echo "  (no WIP markers found in task docs)"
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
