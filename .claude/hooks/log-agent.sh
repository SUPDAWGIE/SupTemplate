#!/usr/bin/env bash
# log-agent.sh — SubagentStop hook: logs subagent task completions.
# Input: JSON on stdin.

set +e

INPUT=$(cat)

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

mkdir -p "$SESSION_LOG_DIR" 2>/dev/null
echo "$TIMESTAMP  subagent=$AGENT_NAME  status=$STATUS" >> "$SESSION_LOG_DIR/agent-audit.log" 2>/dev/null

exit 0
