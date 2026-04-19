#!/usr/bin/env bash
# claude-shadow-commit.sh — PostToolUse(Edit|MultiEdit|Write) hook, OPT-IN.
# Commits Claude-authored text edits to refs/heads/claude-shadow using an isolated
# GIT_INDEX_FILE so the real index and HEAD stay clean.
# Review in your git UI: Branches -> claude-shadow.
# Exit 0 always (PostToolUse cannot block).
# Enable via extras/shadow-branch.md.

set +e

SHADOW_REF="refs/heads/claude-shadow"
cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" || exit 0

GIT_DIR_PATH=$(git rev-parse --git-dir 2>/dev/null)
[ -z "$GIT_DIR_PATH" ] && exit 0

export GIT_INDEX_FILE="$GIT_DIR_PATH/claude-shadow.index"

PARENT=$(git rev-parse -q --verify "$SHADOW_REF" 2>/dev/null)
[ -z "$PARENT" ] && PARENT=$(git rev-parse HEAD 2>/dev/null)
[ -z "$PARENT" ] && { unset GIT_INDEX_FILE; exit 0; }

git read-tree "$PARENT" 2>/dev/null || { unset GIT_INDEX_FILE; exit 0; }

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

TREE=$(git write-tree 2>/dev/null)
PARENT_TREE=$(git rev-parse "$PARENT^{tree}" 2>/dev/null)

if [ -n "$TREE" ] && [ "$TREE" != "$PARENT_TREE" ]; then
    MSG="claude auto: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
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
