#!/usr/bin/env bash
# log-agent.sh — SubagentStop hook: logs subagent task completions.
# Input: JSON on stdin.

set +e

INPUT=$(cat)

# Parse agent identity. Claude Code has used different JSON keys across versions:
#   - subagent_type (current, matches Task tool parameter)
#   - agent_name (older)
# Try both; fall back to "unknown" only if neither is present.
if command -v jq >/dev/null 2>&1; then
    AGENT_NAME=$(echo "$INPUT" | jq -r '.subagent_type // .agent_name // "unknown"' 2>/dev/null)
    STATUS=$(echo "$INPUT" | jq -r '.status // .outcome // "completed"' 2>/dev/null)
else
    AGENT_NAME=$(echo "$INPUT" | grep -oE '"(subagent_type|agent_name)"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed -E 's/^[^:]*:[[:space:]]*"//;s/"$//')
    [ -z "$AGENT_NAME" ] && AGENT_NAME="unknown"
    STATUS="completed"
fi

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
SESSION_LOG_DIR="production/session-logs"
AUDIT_LOG="$SESSION_LOG_DIR/agent-audit.log"
ROTATE_BYTES=$((1 * 1024 * 1024))  # 1 MB

mkdir -p "$SESSION_LOG_DIR" 2>/dev/null

# --- Rotate audit log if it's grown too large ---
# Same policy as session-stop.sh: monthly archive bucket, truncate live log.
if [ -f "$AUDIT_LOG" ]; then
    LOG_SIZE=$(wc -c < "$AUDIT_LOG" 2>/dev/null | tr -d ' ')
    if [ "${LOG_SIZE:-0}" -gt "$ROTATE_BYTES" ] 2>/dev/null; then
        ARCHIVE_MONTH=$(date '+%Y-%m')
        ARCHIVE_PATH="$SESSION_LOG_DIR/agent-audit.$ARCHIVE_MONTH.log"
        cat "$AUDIT_LOG" >> "$ARCHIVE_PATH" 2>/dev/null
        : > "$AUDIT_LOG"
    fi
fi

echo "$TIMESTAMP  subagent=$AGENT_NAME  status=$STATUS" >> "$AUDIT_LOG" 2>/dev/null

exit 0
