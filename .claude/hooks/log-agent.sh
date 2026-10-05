#!/usr/bin/env bash
# log-agent.sh — SubagentStop hook: logs subagent task completions.
# Input: JSON on stdin.

set +e

INPUT=$(cat)

# Parse agent identity. Claude Code's JSON shape shifts across versions: some payloads put
# the type at the top level (subagent_type / agent_type / agent_name), others nest it under
# tool_input (Task-tool style) or params. The ladder tries every known location; "unknown"
# only when none is present.
if command -v jq >/dev/null 2>&1; then
    AGENT_NAME=$(echo "$INPUT" | jq -r '
        .agent_type //
        .subagent_type //
        .tool_input.agent_type //
        .tool_input.subagent_type //
        .agent_name //
        .tool_input.agent_name //
        .params.agent_type //
        .params.subagent_type //
        .params.agent_name //
        "unknown"
    ' 2>/dev/null)
    STATUS=$(echo "$INPUT" | jq -r '.status // .outcome // "completed"' 2>/dev/null)
fi
if [ -z "$AGENT_NAME" ]; then
    # No jq (or jq failed): grep/sed fallback over the same key names.
    AGENT_NAME=$(echo "$INPUT" | grep -oE '"(agent_type|subagent_type|agent_name)"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed -E 's/^[^:]*:[[:space:]]*"//;s/"$//')
    [ -z "$AGENT_NAME" ] && AGENT_NAME="unknown"
fi
[ -z "$STATUS" ] && STATUS="completed"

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

# On "unknown", keep the raw stdin so the payload shape can be inspected and the parse
# ladder above refined. Self-limiting: only appends when the primary parse failed.
if [ "$AGENT_NAME" = "unknown" ]; then
    echo "[$TIMESTAMP] $INPUT" >> "$SESSION_LOG_DIR/agent-audit-raw.log" 2>/dev/null
fi

exit 0
