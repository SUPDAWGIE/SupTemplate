#!/usr/bin/env bash
# find-placeholders.sh — Scan the template for unresolved [PLACEHOLDER] markers.
# Exit code 0 if clean, 1 if any remain. Paths scanned match init.sh.

set +e

PATTERNS=(
    '\[PROJECT_NAME\]'
    '\[PROJECT_DESCRIPTION\]'
    '\[BUILD_COMMAND\]'
    '\[TEST_COMMAND\]'
    '\[PRIMARY_LANGUAGE\]'
    '\[LOG_CATEGORY_PREFIX\]'
    '\[SKILL_PREFIX\]'
    '\[CLASS_PREFIX\]'
)

TARGETS=$(find \
    CLAUDE.md AGENTS.md README.md START_HERE.md CHANGELOG.md \
    .claude wiki memory docs extras \
    -type f \
    \( -name "*.md" -o -name "*.sh" -o -name "*.ps1" -o -name "*.json" -o -name "*.example" -o -name "*.txt" \) \
    2>/dev/null)

COUNT=0
for pattern in "${PATTERNS[@]}"; do
    HITS=$(echo "$TARGETS" | xargs -I{} grep -Hn -E "$pattern" "{}" 2>/dev/null)
    if [ -n "$HITS" ]; then
        echo "=== $pattern ==="
        echo "$HITS"
        echo ""
        COUNT=$((COUNT + $(echo "$HITS" | wc -l)))
    fi
done

if [ "$COUNT" -gt 0 ]; then
    echo "$COUNT unresolved placeholder hit(s). Re-run ./init.sh or fix by hand."
    exit 1
fi

echo "No unresolved placeholders. Template is clean."
exit 0
