#!/usr/bin/env bash
# validate-commit.sh — PreToolUse(Bash) hook, OPT-IN.
# Warns on BOM in staged text files, possible secrets, build-reminder.
# Enable by adding to settings.json PreToolUse.Bash hooks array.
# Exit 0 always (non-blocking).

set +e

INPUT=$(cat)

if command -v jq >/dev/null 2>&1; then
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)
else
    COMMAND=$(echo "$INPUT" | grep -oE '"command"[[:space:]]*:[[:space:]]*"[^"]*"' | sed 's/"command"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi

if ! echo "$COMMAND" | grep -qE '(^|[[:space:]&|;])git[[:space:]]+commit'; then
    exit 0
fi

WARNINGS=()

STAGED_TEXT=$(git diff --cached --name-only --diff-filter=ACM 2>/dev/null | grep -E '\.(md|txt|json|yaml|yml|toml|sh|ps1|js|ts|py|rs|go|java|rb|php|html|css)$' | head -20 || true)

if [ -n "$STAGED_TEXT" ]; then
    while IFS= read -r FILE; do
        [ -z "$FILE" ] && continue
        [ -f "$FILE" ] || continue
        FIRST3=$(head -c 3 "$FILE" 2>/dev/null | od -An -tx1 2>/dev/null | tr -d ' \n')
        if [ "$FIRST3" = "efbbbf" ]; then
            WARNINGS+=("BOM detected in staged file: $FILE")
            WARNINGS+=("  bash:  perl -i -pe 'BEGIN{\$/=\\3} s/^\\xEF\\xBB\\xBF//' \"$FILE\"")
            WARNINGS+=("  pwsh:  (Get-Content \"$FILE\" -Raw) -replace '^\\uFEFF','' | Set-Content \"$FILE\" -NoNewline -Encoding UTF8")
        fi
    done <<< "$STAGED_TEXT"
fi

STAGED_ANY=$(git diff --cached --name-only 2>/dev/null)
if [ -n "$STAGED_ANY" ]; then
    SECRET_HIT=$(git diff --cached -U0 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ ' | grep -iE '(aws_secret_access_key|AKIA[0-9A-Z]{16}|-----BEGIN (RSA|OPENSSH|EC) PRIVATE KEY-----|password\s*=\s*["\x27][^"\x27]{8,})' | head -3 || true)
    if [ -n "$SECRET_HIT" ]; then
        WARNINGS+=("Potential secret in staged diff:")
        while IFS= read -r HIT; do
            WARNINGS+=("  $(echo "$HIT" | cut -c1-140)")
        done <<< "$SECRET_HIT"
    fi
fi

if [ -n "$STAGED_ANY" ] && [ -f ".claude/rules/build.md" ]; then
    WARNINGS+=("Reminder: ran your build and tests? See .claude/rules/build.md")
fi

if [ ${#WARNINGS[@]} -gt 0 ]; then
    {
        echo ""
        echo "=== Pre-Commit Checks ==="
        for W in "${WARNINGS[@]}"; do
            echo "  !  $W"
        done
        echo "========================="
        echo ""
    } >&2
fi

exit 0
