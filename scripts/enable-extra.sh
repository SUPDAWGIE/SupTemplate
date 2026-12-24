#!/usr/bin/env bash
# enable-extra.sh — Apply an opt-in feature from extras/.
# Usage: ./scripts/enable-extra.sh <name>
# Names: obsidian-plugin, shadow-branch, mcp-servers, ask-vault, run-dashboard, claude-mods
# (authoritative list = the *.md files in extras/; run with no args to print it)

set -e

NAME="$1"

if [ -z "$NAME" ]; then
    echo "Usage: $0 <name>"
    echo ""
    echo "Available extras:"
    if [ -d "extras" ]; then
        for f in extras/*.md; do
            [ "$(basename "$f")" = "README.md" ] && continue
            echo "  - $(basename "$f" .md)"
        done
    fi
    exit 1
fi

EXTRA_FILE="extras/${NAME}.md"

if [ ! -f "$EXTRA_FILE" ]; then
    echo "No such extra: $NAME"
    echo "Looked for: $EXTRA_FILE"
    exit 1
fi

echo "=== extras/${NAME}.md ==="
cat "$EXTRA_FILE"
echo ""
echo "======================================"
echo ""
echo "This script does NOT auto-edit settings.json. Follow the snippets above by hand."
echo "Reason: settings.json merging is sensitive, and users have different existing configurations."
echo ""
echo "After applying:"
echo "  1. Verify settings.json is valid JSON: jq . .claude/settings.json"
echo "  2. Start a new Claude session to pick up the change"
echo "  3. Run /hook-check (optional skill) to verify hooks fire"
