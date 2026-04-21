#!/usr/bin/env bash
# claude-shadow-commit.sh — PostToolUse(Edit|MultiEdit|Write) hook, OPT-IN.
# Commits Claude-authored text edits to refs/heads/claude-shadow using an isolated
# GIT_INDEX_FILE so the real index and HEAD stay clean.
# Review in your git UI: Branches -> claude-shadow.
# Exit 0 always (PostToolUse cannot block).
# Enable via extras/shadow-branch.md.

set +e

# --- Tracked extensions (fast-path early-exit) ------------------------------
# If the tool's target file extension is NOT in this list, skip everything
# (validation, shadow commit, git walk). Saves ~3s on the majority of edits
# that don't need shadow-committing (e.g. build output, JSON config).
#
# Default: '.md' only. Docs-first is the safest universal default — almost
# every project wants markdown tracked.
#
# Projects add languages to taste. Examples:
#   TRACKED_EXTS=(.md .py .ts .tsx .js .jsx)           # Python + TS app
#   TRACKED_EXTS=(.md .rs .toml)                        # Rust project
#   TRACKED_EXTS=(.md .go .mod)                         # Go project
#   TRACKED_EXTS=(.md .java .kt .gradle)                # JVM project
#   TRACKED_EXTS=(.md .cs .csproj)                      # C# project
#   TRACKED_EXTS=(.md .cpp .h .hpp .cmake)              # C++ project
#
# This is the FAST-PATH allowlist (what gets early-exited).
# `SHADOW_INCLUDE` env var below still controls the FALLBACK pathspec walk
# when the tool's file can't be identified from stdin.
TRACKED_EXTS=(.md)

# --- Parse tool target file from stdin JSON ---------------------------------
# jq is often unavailable on Windows Git Bash — fall back to grep/sed.
INPUT=$(cat 2>/dev/null)
TOOL_FILE=""
if [ -n "$INPUT" ]; then
    if command -v jq >/dev/null 2>&1; then
        TOOL_FILE=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
    fi
    if [ -z "$TOOL_FILE" ]; then
        TOOL_FILE=$(echo "$INPUT" | grep -oE '"file_path"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"file_path"[[:space:]]*:[[:space:]]*"//;s/"$//')
    fi
fi

# --- Fast path: skip everything if extension isn't tracked ------------------
# Only runs when TOOL_FILE is known — falls through to the full allowlist walk
# if stdin was absent or unparseable (defense in depth).
if [ -n "$TOOL_FILE" ]; then
    TOOL_FILE_NORM=$(echo "$TOOL_FILE" | sed 's|\\|/|g')
    TOOL_FILE_LOWER="${TOOL_FILE_NORM,,}"

    MATCHED=0
    for ext in "${TRACKED_EXTS[@]}"; do
        case "$TOOL_FILE_LOWER" in
            *"$ext") MATCHED=1; break ;;
        esac
    done

    if [ "$MATCHED" -eq 0 ]; then
        exit 0
    fi
fi

SHADOW_REF="refs/heads/claude-shadow"
STATE_FILE="production/session-state/active.md"
cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" || exit 0

# --- Pull the current feature name from active.md's STATUS block ------------
# Expected format in active.md:
#   <!-- STATUS -->
#   Feature: Foo bar
#   Task: ...
#   <!-- /STATUS -->
# Falls through silently if file / block / line is missing.
FEATURE=""
if [ -f "$STATE_FILE" ]; then
    FEATURE=$(sed -n '/<!-- STATUS -->/,/<!-- \/STATUS -->/p' "$STATE_FILE" 2>/dev/null \
        | grep -iE '^Feature:' \
        | head -1 \
        | sed -E 's/^[Ff]eature:[[:space:]]*//' \
        | sed 's/[[:space:]]*$//')
    # Skip placeholder values from the bootstrap template
    case "$FEATURE" in
        ""|"(none)"|"(idle)") FEATURE="" ;;
    esac
    # Cap at 60 chars so the commit subject stays scannable
    if [ ${#FEATURE} -gt 60 ]; then
        FEATURE="${FEATURE:0:57}..."
    fi
fi

GIT_DIR_PATH=$(git rev-parse --git-dir 2>/dev/null)
[ -z "$GIT_DIR_PATH" ] && exit 0

# Isolated scratch index so the real index stays clean for your git UI.
export GIT_INDEX_FILE="$GIT_DIR_PATH/claude-shadow.index"

# Parent is the current shadow tip, else HEAD (first-run bootstrap).
PARENT=$(git rev-parse -q --verify "$SHADOW_REF" 2>/dev/null)
[ -z "$PARENT" ] && PARENT=$(git rev-parse HEAD 2>/dev/null)
[ -z "$PARENT" ] && { unset GIT_INDEX_FILE; exit 0; }

git read-tree "$PARENT" 2>/dev/null || { unset GIT_INDEX_FILE; exit 0; }

# --- Stage the edit ---------------------------------------------------------
# When we know the tool's target file, use a targeted `git add` (~100ms).
# Falls back to the full allowlist walk (~2s) only when TOOL_FILE couldn't be
# parsed from stdin, so single-file edits get the fast path by default.
if [ -n "$TOOL_FILE" ]; then
    # Normalize: strip project-root prefix (handles both POSIX and Windows paths),
    # convert backslashes to forward slashes for git pathspec compatibility.
    REL_FILE=$(echo "$TOOL_FILE" | sed -e 's|\\|/|g' -e "s|^$(pwd)/||" -e "s|^$(pwd -W 2>/dev/null)/||i")
    git add -- "$REL_FILE" 2>/dev/null
else
    # --- Full allowlist walk (fallback) -------------------------------------
    # SHADOW_INCLUDE env var lets users override the include patterns without
    # editing the script. Space-separated globs relative to repo root.
    INCLUDE_DEFAULT='**/*.md **/*.txt **/*.json **/*.yaml **/*.yml **/*.toml **/*.ini **/*.sh **/*.ps1 **/*.js **/*.ts **/*.tsx **/*.jsx **/*.py **/*.rs **/*.go **/*.java **/*.rb **/*.php **/*.cs **/*.c **/*.cpp **/*.h **/*.hpp **/*.swift **/*.kt **/*.sql'
    INCLUDE="${SHADOW_INCLUDE:-$INCLUDE_DEFAULT}"

    EXCLUDE_COMMON=(
        ':(exclude,top)node_modules/**'
        ':(exclude,top)dist/**'
        ':(exclude,top)build/**'
        ':(exclude,top)target/**'
        ':(exclude,top).venv/**'
        ':(exclude,top)venv/**'
        ':(exclude,top)__pycache__/**'
        ':(exclude,top).pytest_cache/**'
        ':(exclude,top).claude/worktrees/**'
        ':(exclude,top).raw/**'
        ':(exclude,top)production/session-logs/**'
    )

    PATHSPEC=()
    for pat in $INCLUDE; do PATHSPEC+=(":(glob,top)$pat"); done
    for e in "${EXCLUDE_COMMON[@]}"; do PATHSPEC+=("$e"); done

    git add -A -- "${PATHSPEC[@]}" 2>/dev/null
fi

TREE=$(git write-tree 2>/dev/null)
PARENT_TREE=$(git rev-parse "$PARENT^{tree}" 2>/dev/null)

if [ -n "$TREE" ] && [ "$TREE" != "$PARENT_TREE" ]; then
    # Build an informative-but-short message: "<primary-file> +<ins>/-<del>[ (+N more)]"
    # Numstat fields are tab-separated: insertions, deletions, filename.
    # Binary files show "-\t-\tfilename" — coerce with +0 so they count as 0.
    STATS=$(git diff-tree -r --numstat "$PARENT" "$TREE" 2>/dev/null)
    FILE_COUNT=$(echo "$STATS" | grep -c .)
    INS_DEL=$(echo "$STATS" | awk -F'\t' '{ins+=$1+0; del+=$2+0} END {printf "+%d/-%d", ins, del}')

    # Prefer the tool's actual target file; fall back to first file in the diff.
    # Match by basename — more robust than full-path matching, which breaks on
    # Windows (`D:\...\file.md` in stdin vs `d/.../file.md` in `git diff-tree` output).
    PRIMARY=""
    if [ -n "$TOOL_FILE" ]; then
        TOOL_BASE=$(basename "$TOOL_FILE")
        DIFF_BASENAMES=$(echo "$STATS" | awk -F'\t' '{n=split($3, parts, "/"); print parts[n]}')
        if echo "$DIFF_BASENAMES" | grep -Fxq "$TOOL_BASE"; then
            PRIMARY="$TOOL_BASE"
        fi
    fi
    if [ -z "$PRIMARY" ]; then
        PRIMARY=$(basename "$(echo "$STATS" | head -1 | cut -f3-)")
    fi

    if [ "$FILE_COUNT" -le 1 ]; then
        BODY="$PRIMARY $INS_DEL"
    else
        BODY="$PRIMARY $INS_DEL (+$((FILE_COUNT - 1)) more)"
    fi

    # Prepend the active feature name so /shadow-log groups by work unit.
    # Falls back to bare file+delta when STATUS is placeholder or empty.
    if [ -n "$FEATURE" ]; then
        MSG="[$FEATURE] $BODY"
    else
        MSG="$BODY"
    fi

    COMMIT=$(
        GIT_AUTHOR_NAME="Claude Code" \
        GIT_AUTHOR_EMAIL="noreply@anthropic.com" \
        GIT_COMMITTER_NAME="Claude Code" \
        GIT_COMMITTER_EMAIL="noreply@anthropic.com" \
        git commit-tree "$TREE" -p "$PARENT" -m "$MSG" 2>/dev/null
    )
    [ -n "$COMMIT" ] && git update-ref "$SHADOW_REF" "$COMMIT" "$PARENT" 2>/dev/null
fi

unset GIT_INDEX_FILE
exit 0
