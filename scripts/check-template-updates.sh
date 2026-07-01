#!/usr/bin/env bash
# check-template-updates.sh — Diff local template-version.txt against upstream.
# Fetches the upstream CHANGELOG.md and reports version drift.
# Set UPSTREAM_URL env var to point at your template's remote CHANGELOG.

set +e

UPSTREAM_URL="${UPSTREAM_URL:-}"

if [ -z "$UPSTREAM_URL" ]; then
    echo "No UPSTREAM_URL configured."
    echo "Set it to your template's raw CHANGELOG.md URL, e.g.:"
    echo "  export UPSTREAM_URL=https://raw.githubusercontent.com/<user>/SupTemplate/main/CHANGELOG.md"
    echo ""
    echo "Or edit this script to hardcode it."
    exit 2
fi

LOCAL_VERSION=$(cat template-version.txt 2>/dev/null || echo "unknown")
echo "Local template version: $LOCAL_VERSION"
echo ""

TMP=$(mktemp 2>/dev/null || echo "/tmp/supt-upstream-$$.md")

if command -v curl >/dev/null 2>&1; then
    curl -sL -o "$TMP" "$UPSTREAM_URL" || { echo "Failed to fetch $UPSTREAM_URL"; exit 1; }
elif command -v wget >/dev/null 2>&1; then
    wget -q -O "$TMP" "$UPSTREAM_URL" || { echo "Failed to fetch $UPSTREAM_URL"; exit 1; }
else
    echo "Neither curl nor wget available. Install one."
    exit 1
fi

# Extract upstream's latest version line
UPSTREAM_VERSION=$(grep -E '^## \[' "$TMP" | head -1 | sed -E 's/^## \[([^]]+)\].*/\1/')
echo "Upstream latest version: ${UPSTREAM_VERSION:-unknown}"
echo ""

if [ "$LOCAL_VERSION" = "$UPSTREAM_VERSION" ]; then
    echo "You are up to date."
    rm -f "$TMP"
    exit 0
fi

echo "Upstream has changed. Recent entries:"
echo "---"
# Print everything up to the local version's entry (approx)
awk -v local="$LOCAL_VERSION" '
    /^## \[/ {
        if (seen_local) exit
        if ($0 ~ "\\[" local "\\]") { seen_local = 1; next }
        print
        next
    }
    { if (!seen_local) print }
' "$TMP"
echo "---"
echo ""
echo "Review the changes, then cherry-pick improvements into your project."
echo "Back-port guide: docs/guide/back-port-from-upstream.md"

rm -f "$TMP"
