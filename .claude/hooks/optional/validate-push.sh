#!/usr/bin/env bash
# validate-push.sh — PreToolUse(Bash) hook, OPT-IN.
# Warns when pushing to protected branches. Override via PROTECTED_BRANCHES env var.

set +e

INPUT=$(cat)

if command -v jq >/dev/null 2>&1; then
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
else
    COMMAND=$(echo "$INPUT" | grep -oE '"command"[[:space:]]*:[[:space:]]*"[^"]*"' | sed 's/"command"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi

if ! echo "$COMMAND" | grep -qE '^git[[:space:]]+push'; then
    exit 0
fi

CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
PROTECTED_BRANCHES="${PROTECTED_BRANCHES:-main master develop trunk release}"
MATCHED=""

for branch in $PROTECTED_BRANCHES; do
    if [ "$CURRENT_BRANCH" = "$branch" ]; then
        MATCHED="$branch"
        break
    fi
    if echo "$COMMAND" | grep -qE "[[:space:]]${branch}([[:space:]]|$)"; then
        MATCHED="$branch"
        break
    fi
done

if [ -n "$MATCHED" ]; then
    echo "" >&2
    echo "!! Push to protected branch '$MATCHED' detected." >&2
    echo "   Ensure build and tests passed before pushing." >&2
    echo "" >&2
    # exit 2   # uncomment to harden from warning to block
fi

exit 0
