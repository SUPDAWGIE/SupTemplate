#!/usr/bin/env bash
# log-skill.sh — skill-usage telemetry. Wire to TWO events for full coverage:
#   PreToolUse(matcher: Skill)  -> catches skills invoked via the Skill tool
#   UserPromptSubmit            -> catches user-typed /<name> slash commands
#                                  (the client pre-expands these, so they never
#                                   reach the Skill tool; we sniff the prompt text)
# Appends one line per invocation to production/session-logs/skill-usage.log so a
# reporting script can show how often + when each skill is used.
# Defensive: jq-with-grep-fallback, size-rotated, always exit 0.
#
# [SKILL_PREFIX] is the project's optional skill-name prefix. Leave it EMPTY to
# match any skill name (the template default). Set it (e.g. "acme-") to scope
# telemetry to house skills only.

set +e

SKILL_PREFIX="[SKILL_PREFIX]"
# Treat the un-substituted placeholder as empty (no-filter default). The guard
# sentinel is quote-split so init's placeholder substitution rewrites ONLY the
# assignment above, never this guard literal; otherwise a configured prefix would
# rewrite the guard to match itself and blank the filter.
case "$SKILL_PREFIX" in "["SKILL_PREFIX"]"|"") SKILL_PREFIX="" ;; esac

INPUT=$(cat)

SKILL=""
VIA=""
SESSION=""

if command -v jq >/dev/null 2>&1; then
    SESSION=$(echo "$INPUT" | jq -r '.session_id // ""' 2>/dev/null)
    # Skill-tool path: skill name lives under tool_input (shape shifts across versions)
    SKILL=$(echo "$INPUT" | jq -r '.tool_input.skill // .skill // .params.skill // ""' 2>/dev/null)
fi

if [ -n "$SKILL" ]; then
    VIA="tool"
else
    # UserPromptSubmit (or jq absent): sniff the prompt text for a slash command.
    PROMPT=$(echo "$INPUT" | jq -r '.prompt // ""' 2>/dev/null)
    [ -z "$PROMPT" ] && PROMPT="$INPUT"
    if [ -n "$SKILL_PREFIX" ]; then
        NAME_RE="${SKILL_PREFIX}[a-z0-9-]+"
    else
        NAME_RE="[a-z][a-z0-9-]+"
    fi
    # Match the client command marker first, then a bare leading slash command.
    SKILL=$(echo "$PROMPT" | grep -oE "command-name>/?${NAME_RE}" | head -1 | grep -oE "${NAME_RE}")
    [ -z "$SKILL" ] && SKILL=$(echo "$PROMPT" | grep -oE "(^|[^a-z])/${NAME_RE}" | head -1 | grep -oE "${NAME_RE}")
    [ -n "$SKILL" ] && VIA="slash"
fi

# Nothing skill-related in this event (the common UserPromptSubmit case): no-op.
[ -z "$SKILL" ] && exit 0

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
SESSION_LOG_DIR="production/session-logs"
USAGE_LOG="$SESSION_LOG_DIR/skill-usage.log"
ROTATE_BYTES=$((1 * 1024 * 1024))  # 1 MB, same policy as log-agent.sh

mkdir -p "$SESSION_LOG_DIR" 2>/dev/null

if [ -f "$USAGE_LOG" ]; then
    LOG_SIZE=$(wc -c < "$USAGE_LOG" 2>/dev/null | tr -d ' ')
    if [ "${LOG_SIZE:-0}" -gt "$ROTATE_BYTES" ] 2>/dev/null; then
        ARCHIVE_MONTH=$(date '+%Y-%m')
        cat "$USAGE_LOG" >> "$SESSION_LOG_DIR/skill-usage.$ARCHIVE_MONTH.log" 2>/dev/null
        : > "$USAGE_LOG"
    fi
fi

echo "$TIMESTAMP  skill=$SKILL  via=${VIA:-unknown}  session=${SESSION:-?}" >> "$USAGE_LOG" 2>/dev/null

exit 0
