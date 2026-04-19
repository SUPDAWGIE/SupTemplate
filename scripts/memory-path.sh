#!/usr/bin/env bash
# memory-path.sh — Resolve the user-scoped Claude Code memory directory for this project.
#
# Claude Code stores per-project memory under ~/.claude/projects/<path-hash>/memory/
# where <path-hash> is derived from the absolute path of the project root.
# This script prints the absolute path on stdout, and creates the dir if missing.

set -e

# Find the project root (directory containing template-version.txt, CLAUDE.md, or .git)
find_project_root() {
    local d
    d="$(pwd)"
    while [ "$d" != "/" ] && [ "$d" != "" ]; do
        if [ -f "$d/template-version.txt" ] || [ -f "$d/CLAUDE.md" ] || [ -d "$d/.git" ]; then
            echo "$d"
            return
        fi
        d="$(dirname "$d")"
    done
    echo "$(pwd)"
}

PROJECT_ROOT="$(find_project_root)"

# Claude Code's path hashing replaces common separators with dashes.
# The exact scheme is: replace drive letter + path separators with hyphens and omit the leading slash.
# Example on Windows: D:\Development\Projects\MyApp -> D--Development-Projects-MyApp
# Example on macOS/Linux: /home/user/myapp -> -home-user-myapp
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*)
        # Windows via Git Bash — convert /d/... back to D:\...
        ABS_PATH="$(cygpath -w "$PROJECT_ROOT" 2>/dev/null || echo "$PROJECT_ROOT")"
        HASH="$(echo "$ABS_PATH" | sed -e 's/\\/-/g' -e 's/:/-/g' -e 's|/|-|g')"
        CLAUDE_HOME="$USERPROFILE/.claude"
        [ -z "$USERPROFILE" ] && CLAUDE_HOME="$HOME/.claude"
        ;;
    *)
        ABS_PATH="$PROJECT_ROOT"
        HASH="$(echo "$ABS_PATH" | sed -e 's|/|-|g')"
        CLAUDE_HOME="$HOME/.claude"
        ;;
esac

MEM_DIR="$CLAUDE_HOME/projects/$HASH/memory"

mkdir -p "$MEM_DIR" 2>/dev/null || true
echo "$MEM_DIR"
