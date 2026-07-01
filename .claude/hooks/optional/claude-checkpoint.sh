#!/usr/bin/env bash
# claude-checkpoint.sh — PreToolUse(Edit|MultiEdit|Write) hook.
#
# Writes file-history snapshots in the format used by Claude Desktop / Claude
# Code IDE plugins, so the panfotis/claude-changes VS Code extension (and any
# future port) can show file-level diffs + per-message timeline + revert UI for
# CLI-launched Claude sessions. Without this, file-history is empty for CLI
# work because only the IDE plugin entrypoint writes checkpoints.
#
# Schema (reverse-engineered from a real claude-desktop session, 2026-04-30):
#   ~/.claude/file-history/<session_id>/<sha256-first-16>@v<n>   (raw before-state)
#   ~/.claude/projects/<dir-name>/<session_id>.jsonl  +=  one line:
#     {"type":"file-history-snapshot","messageId":"<uuid>","snapshot":{
#       "messageId":"<uuid>",
#       "trackedFileBackups":{"<abs_path>":{"backupFileName":"<n>@v<v>","version":<v>,"backupTime":"<iso>"}},
#       "timestamp":"<iso>"
#     },"isSnapshotUpdate":<bool>}
#
# Exit 0 always (PreToolUse is non-blocking by design here).

set +e

INPUT=$(cat 2>/dev/null)
[ -z "$INPUT" ] && exit 0

# --- 1. Parse tool_input.file_path + session_id (jq fast path, grep fallback) ---
TOOL_FILE=""
SESSION_ID=""
if command -v jq >/dev/null 2>&1; then
    TOOL_FILE=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
    SESSION_ID=$(echo "$INPUT" | jq -r '.session_id // .sessionId // empty' 2>/dev/null)
fi
if [ -z "$TOOL_FILE" ]; then
    TOOL_FILE=$(echo "$INPUT" | grep -oE '"file_path"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"file_path"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi
if [ -z "$SESSION_ID" ]; then
    SESSION_ID=$(echo "$INPUT" | grep -oE '"session_id"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/"session_id"[[:space:]]*:[[:space:]]*"//;s/"$//')
fi
[ -z "$TOOL_FILE" ] && exit 0

# --- 2. Fallback session-id detection: most recently modified JSONL ---
# Claude Code derives the project dir name from the Windows-style absolute path
# (e.g. "D:\Development\Projects\YourProject" → "D--Development-Projects-YourProject"),
# NOT from the POSIX-style path Git Bash gives by default. Use `pwd -W` so the
# replacement matches Claude's own dir-name scheme.
if PWD_WIN=$(pwd -W 2>/dev/null) && [ -n "$PWD_WIN" ]; then
    PROJ_DIR_NAME=$(echo "$PWD_WIN" | sed 's|[^a-zA-Z0-9]|-|g')
else
    PROJ_DIR_NAME=$(pwd | sed 's|[^a-zA-Z0-9]|-|g')
fi
PROJECTS_DIR="$HOME/.claude/projects/$PROJ_DIR_NAME"
if [ -z "$SESSION_ID" ] && [ -d "$PROJECTS_DIR" ]; then
    LATEST_JSONL=$(ls -t "$PROJECTS_DIR"/*.jsonl 2>/dev/null | head -1)
    [ -n "$LATEST_JSONL" ] && SESSION_ID=$(basename "$LATEST_JSONL" .jsonl)
fi
[ -z "$SESSION_ID" ] && exit 0

# --- 3. Compute backup filename: sha256(abs_path)[:16] + @v<n> ---
HASH16=$(echo -n "$TOOL_FILE" | sha256sum | cut -c1-16)
HISTORY_DIR="$HOME/.claude/file-history/$SESSION_ID"
mkdir -p "$HISTORY_DIR" 2>/dev/null

VERSION=1
while [ -e "$HISTORY_DIR/$HASH16@v$VERSION" ]; do
    VERSION=$((VERSION + 1))
done
BACKUP_NAME="$HASH16@v$VERSION"

# --- 4. Save the BEFORE-state of the file ---
# tool_input.file_path is typically a Windows-style abs path like
# "D:\Development\Projects\YourProject\src\example.ts". Convert to a Git-Bash-readable
# /d/... path first, fall back to the raw path. If neither exists (Write-to-new),
# create an empty backup so the plugin shows it as "added".
LOCAL_PATH=$(echo "$TOOL_FILE" | sed -E 's|^([A-Za-z]):[/\\]|/\L\1/|; s|\\|/|g')
if [ -f "$LOCAL_PATH" ]; then
    cp "$LOCAL_PATH" "$HISTORY_DIR/$BACKUP_NAME" 2>/dev/null
elif [ -f "$TOOL_FILE" ]; then
    cp "$TOOL_FILE" "$HISTORY_DIR/$BACKUP_NAME" 2>/dev/null
else
    : > "$HISTORY_DIR/$BACKUP_NAME"
fi

# --- 5. Append file-history-snapshot to the session JSONL ---
JSONL="$PROJECTS_DIR/$SESSION_ID.jsonl"
# JSONL must exist for the plugin to find it. If not present yet (very early
# in a session, before Claude logs anything), skip — we'll catch the next edit.
[ ! -f "$JSONL" ] && exit 0

# RFC3339 timestamp with milliseconds (matches claude-desktop's format)
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%S.000Z")

gen_uuid() {
    if command -v uuidgen >/dev/null 2>&1; then
        uuidgen | tr '[:upper:]' '[:lower:]'
    elif command -v python >/dev/null 2>&1; then
        python -c 'import uuid; print(uuid.uuid4())' 2>/dev/null
    else
        # Last-resort pseudo-UUID from /dev/urandom hex
        printf '%s-%s-%s-%s-%s' \
            "$(head -c 4 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
            "$(head -c 2 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
            "$(head -c 2 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
            "$(head -c 2 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
            "$(head -c 6 /dev/urandom | od -An -tx1 | tr -d ' \n')"
    fi
}
TOP_MSG_ID=$(gen_uuid)
SNAP_MSG_ID=$(gen_uuid)

# Detect first-snapshot vs update: scan JSONL for prior snapshot lines
IS_UPDATE=false
grep -q '"type":"file-history-snapshot"' "$JSONL" 2>/dev/null && IS_UPDATE=true

# JSON-escape the file path: backslashes must be doubled, quotes escaped.
ESCAPED_PATH=$(printf '%s' "$TOOL_FILE" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')

# Single-line JSON append (atomic for sub-PIPE_BUF writes via O_APPEND).
printf '{"type":"file-history-snapshot","messageId":"%s","snapshot":{"messageId":"%s","trackedFileBackups":{"%s":{"backupFileName":"%s","version":%s,"backupTime":"%s"}},"timestamp":"%s"},"isSnapshotUpdate":%s}\n' \
    "$TOP_MSG_ID" "$SNAP_MSG_ID" "$ESCAPED_PATH" "$BACKUP_NAME" "$VERSION" "$TIMESTAMP" "$TIMESTAMP" "$IS_UPDATE" \
    >> "$JSONL"

exit 0
