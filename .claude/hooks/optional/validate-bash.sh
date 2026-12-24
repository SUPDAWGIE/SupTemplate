#!/usr/bin/env bash
# validate-bash.sh — PreToolUse(Bash) hook, OPT-IN.
# Consolidated validator that replaces validate-commit.sh + validate-push.sh.
# Single bash / jq startup instead of two = ~220 ms saved per Bash tool call.
#
# Jobs (both non-blocking, exit 0 always; warnings go to stderr):
#   1. git commit — warn on possible secrets in staged diff, build reminder
#   2. git push   — warn on push to protected branches (main / master /
#                   develop / trunk / release, overridable via PROTECTED_BRANCHES)
#
# Enable by adding to settings.json PreToolUse.Bash hooks array.

set +e

INPUT=$(cat)

# Parse command once.
if command -v jq >/dev/null 2>&1; then
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
else
    COMMAND=$(echo "$INPUT" | grep -oE '"command"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"command"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi

[ -z "$COMMAND" ] && exit 0

WARNINGS=()

# ============================================================================
# git commit path — secret scan + build reminder
# ============================================================================
if echo "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+commit'; then
    STAGED_ANY=$(git --no-optional-locks diff --cached --name-only 2>/dev/null)

    if [ -n "$STAGED_ANY" ]; then
        # Shallow secret heuristic — low false-positive patterns only.
        SECRET_HIT=$(git --no-optional-locks diff --cached -U0 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ ' | grep -iE '(aws_secret_access_key|AKIA[0-9A-Z]{16}|-----BEGIN (RSA|OPENSSH|EC) PRIVATE KEY-----|password\s*=\s*["\x27][^"\x27]{8,})' | head -3 || true)
        if [ -n "$SECRET_HIT" ]; then
            WARNINGS+=("Potential secret in staged diff:")
            while IFS= read -r HIT; do
                WARNINGS+=("  $(echo "$HIT" | cut -c1-140)")
            done <<< "$SECRET_HIT"
        fi

        if [ -f ".claude/rules/build.md" ]; then
            WARNINGS+=("Reminder: ran your build and tests? See .claude/rules/build.md")
        fi
    fi

# ============================================================================
# git push path — protected-branch reminder
# ============================================================================
elif echo "$COMMAND" | grep -qE '^git[[:space:]]+push'; then
    CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
    PROTECTED_BRANCHES="${PROTECTED_BRANCHES:-main master develop trunk release}"
    MATCHED_BRANCH=""

    for branch in $PROTECTED_BRANCHES; do
        if [ "$CURRENT_BRANCH" = "$branch" ]; then
            MATCHED_BRANCH="$branch"
            break
        fi
        if echo "$COMMAND" | grep -qE "[[:space:]]${branch}([[:space:]]|$)"; then
            MATCHED_BRANCH="$branch"
            break
        fi
    done

    if [ -n "$MATCHED_BRANCH" ]; then
        WARNINGS+=("Push to protected branch '$MATCHED_BRANCH' detected.")
        WARNINGS+=("Reminder: Ensure build and tests passed before pushing.")
    fi
fi

# Emit once — single formatted block instead of two separate validator outputs.
if [ ${#WARNINGS[@]} -gt 0 ]; then
    {
        echo ""
        echo "=== Bash Pre-Check ==="
        for W in "${WARNINGS[@]}"; do
            echo "  !  $W"
        done
        echo "======================"
        echo ""
    } >&2
fi

exit 0
