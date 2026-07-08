#!/usr/bin/env bash
# session-start.sh — Runs when Claude Code session starts.
# Prints git context, code-health summary, and session-state preview.
# Bootstraps production/session-state/active.md if missing.

set +e

echo ""
echo "=== [PROJECT_NAME] Session Start ==="

BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
if [ -n "$BRANCH" ]; then
    echo ""
    echo "Branch: $BRANCH"
    echo "Recent commits:"
    git log --oneline -5 2>/dev/null | while read -r line; do
        echo "  $line"
    done
fi

TODO_COUNT=0
FIXME_COUNT=0
for SRC in src source lib app; do
    if [ -d "$SRC" ]; then
        N=$(grep -r "TODO" "$SRC" 2>/dev/null | wc -l | tr -d ' ')
        F=$(grep -r "FIXME" "$SRC" 2>/dev/null | wc -l | tr -d ' ')
        TODO_COUNT=$((TODO_COUNT + N))
        FIXME_COUNT=$((FIXME_COUNT + F))
        break
    fi
done
if [ "$TODO_COUNT" -gt 0 ] || [ "$FIXME_COUNT" -gt 0 ]; then
    echo ""
    echo "Code health: ${TODO_COUNT} TODOs, ${FIXME_COUNT} FIXMEs"
fi

TASK_COUNT=0
if [ -d "docs/tasks" ]; then
    TASK_COUNT=$(find docs/tasks -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')
    [ "$TASK_COUNT" -gt 0 ] && echo "In-flight tasks: $TASK_COUNT (in docs/tasks/)"
fi

# --- Project critical rules ---
# Replace with YOUR project's must-never-forget rules, or maintain them in a file.
# Keep it to a handful of one-liners so it stays scannable at session start.
echo ""
echo "CRITICAL RULES (never forget these):"
if [ -f ".claude/critical-rules.txt" ]; then
    sed 's/^/  - /' ".claude/critical-rules.txt"
else
    echo "  (Define your project's critical rules here or in .claude/critical-rules.txt)"
fi

echo ""
echo "BUILD: [BUILD_COMMAND]  |  TESTS: [TEST_COMMAND]"
[ -d "wiki" ] && echo "WIKI: wiki/index.md  |  HOT CACHE: wiki/hot.md"
echo ""

STATE_FILE="production/session-state/active.md"
STATE_DIR="$(dirname "$STATE_FILE")"
if [ ! -f "$STATE_FILE" ]; then
    mkdir -p "$STATE_DIR" 2>/dev/null
    cat > "$STATE_FILE" << 'TEMPLATE'
<!-- STATUS -->
Feature: (none)
Task: (idle)
<!-- /STATUS -->

## Current Task
_No active task. Update this when starting work._

## Progress
- [ ]

## Key Decisions
_None yet._

## Files Being Modified
_None yet._

## Next Steps
_None yet._
TEMPLATE
    echo "[session-start] Created fresh session state: $STATE_FILE"
fi

# --- Trim active.md BEFORE we preview it (trim-on-read) ---
# The guaranteed enforcement point: SessionStart fires on every session start no matter how
# the previous one ended (clean exit, window close, or hard-kill). Keeps active.md a small,
# token-cheap checkpoint; full history is archived losslessly. See trim-active-state.sh.
bash .claude/hooks/trim-active-state.sh 2>/dev/null

if [ -f "$STATE_FILE" ]; then
    echo "=== ACTIVE SESSION STATE ==="
    echo "File: $STATE_FILE"
    echo ""
    echo "Quick preview:"
    head -25 "$STATE_FILE" 2>/dev/null
    TOTAL_LINES=$(wc -l < "$STATE_FILE" 2>/dev/null | tr -d ' ')
    if [ "$TOTAL_LINES" -gt 25 ]; then
        echo "  ... ($TOTAL_LINES total lines — read full file to continue)"
    fi
    echo "=== END PREVIEW ==="
fi

echo "================================"
echo ""

exit 0
