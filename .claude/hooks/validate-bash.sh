#!/usr/bin/env bash
# validate-bash.sh — PreToolUse(Bash) git-safety hook (default template variant).
# Warns (non-blocking) on force-pushes to protected branches, and checks staged
# files for a UTF-8 BOM before commit (BOMs break some compilers and diff tooling).
# Portable POSIX-ish sh; jq-with-grep fallback. Exit 0 always (warnings to stderr).
#
# A richer opt-in variant may live under .claude/hooks/optional/validate-bash.sh.

set +e

INPUT=$(cat)

# Parse the command once.
if command -v jq >/dev/null 2>&1; then
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
else
    COMMAND=$(echo "$INPUT" | grep -oE '"command"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"command"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi

[ -z "$COMMAND" ] && exit 0

WARNINGS=()

# ============================================================================
# git commit path — BOM check on staged files
# ============================================================================
if echo "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+commit'; then
    STAGED=$(git diff --cached --name-only 2>/dev/null | head -50)
    while IFS= read -r FILE; do
        [ -z "$FILE" ] && continue
        [ -f "$FILE" ] || continue
        if head -c3 "$FILE" | od -An -tx1 2>/dev/null | grep -q "ef bb bf"; then
            WARNINGS+=("UTF-8 BOM in staged file: $FILE")
            WARNINGS+=("  strip:  perl -i -pe 'BEGIN{\$/=\\3} s/^\\xEF\\xBB\\xBF//' \"$FILE\"")
        fi
    done <<< "$STAGED"

# ============================================================================
# git push path — force-push + protected-branch reminder
# ============================================================================
elif echo "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+push'; then
    if echo "$COMMAND" | grep -qE '(--force([^-]|$)|--force-with-lease|(^|[[:space:]])-f([[:space:]]|$)|--mirror)'; then
        WARNINGS+=("Force-push detected. This can overwrite remote history irreversibly.")
        WARNINGS+=("The settings.json 'deny' list should block --force on protected branches;")
        WARNINGS+=("if this is intentional, confirm the target branch is a personal branch.")
    fi
    CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
    for branch in main master develop trunk; do
        if [ "$CURRENT_BRANCH" = "$branch" ] || echo "$COMMAND" | grep -qE "[[:space:]]${branch}([[:space:]]|$)"; then
            WARNINGS+=("Push to protected branch '$branch' detected.")
            WARNINGS+=("Reminder: ensure the build succeeded and tests pass before pushing.")
            break
        fi
    done
fi

# Emit once as a single block.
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
