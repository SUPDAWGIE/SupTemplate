#!/usr/bin/env bash
# trim-active-state.sh — Keep active.md a small, token-cheap checkpoint.
#
# Called by BOTH session-start.sh (trim-on-read — the guaranteed enforcement point:
# fires on every session start no matter how the previous session ended, even a
# hard-kill / window-close / crash) and session-stop.sh (per-turn, so a long marathon
# session can't balloon active.md before the next SessionStart trims it). SessionEnd is
# deliberately NOT used — it can silently fail on hard-kill / window-close.
#
# When active.md exceeds the cap, archive the FULL file (lossless) then REWRITE it to a
# canonical skeleton: the 3-line STATUS block + ONLY the newest ">>> ... <<<" pointer,
# placed BELOW the /STATUS marker (so the statusline breadcrumb only ever parses the
# 3-line STATUS block), followed by the empty section headers of the seed shape. History
# is never deleted — it accumulates append-only in active-archive.YYYY-MM.md (local,
# gitignored, grep-able).
#
# Fast-path no-op when the file is already small, so the archive can NEVER re-duplicate the
# same content. This is the load-bearing property: an earlier design truncated with
# `sed '/<!-- \/STATUS -->/q'` ("keep up to /STATUS"), but handoff pointers were prepended
# INSIDE the STATUS markers, so the truncation kept the WHOLE file and faithfully
# re-archived it on every rotation → exponential duplication, zero shrink. The fix is to
# rewrite-to-skeleton, never marker-based truncation.
#
# Deps: grep wc mkdir find mv date only — Windows / git-bash safe.

set +e

STATE_FILE="production/session-state/active.md"
ARCHIVE_DIR="production/session-logs"
CAP_BYTES=$((24 * 1024))   # ~24 KB; STATUS + one START-HERE pointer + section headers sits well under this

[ -f "$STATE_FILE" ] || exit 0
SIZE=$(wc -c < "$STATE_FILE" 2>/dev/null | tr -d ' ')
# Fast path: already small → nothing to do, no lock needed, nothing re-archived.
[ "${SIZE:-0}" -gt "$CAP_BYTES" ] 2>/dev/null || exit 0

mkdir -p "$ARCHIVE_DIR" 2>/dev/null

# --- Serialize across parallel sessions -----------------------------------------
# Several sessions can fire SessionStart/Stop at once, all trimming the same active.md.
# Without a mutex two trims would race the rewrite (shared tmp file + rename) and
# interleave their archive appends. `mkdir` is an atomic create-if-absent on both POSIX
# and Windows/git-bash, so it gives a portable mutex. If a crashed trim ever leaves the
# lock dir behind, break it after 2 minutes so trims never wedge.
LOCK="$ARCHIVE_DIR/.trim-active.lock"
[ -d "$LOCK" ] && find "$LOCK" -maxdepth 0 -mmin +2 -exec rmdir {} \; 2>/dev/null
mkdir "$LOCK" 2>/dev/null || exit 0   # another trim holds it — let that one do the work
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

# Re-check under the lock: a racing trim may have already shrunk the file.
SIZE=$(wc -c < "$STATE_FILE" 2>/dev/null | tr -d ' ')
[ "${SIZE:-0}" -gt "$CAP_BYTES" ] 2>/dev/null || exit 0

TS=$(date '+%Y-%m-%d %H:%M:%S')
ARCHIVE="$ARCHIVE_DIR/active-archive.$(date '+%Y-%m').md"

# 1. Archive the full file, lossless (append). This is the diggable history. The destructive
#    rewrite below is GATED on this append genuinely landing: if the archive can't be written
#    (read-only file, or the path exists as a directory — real Windows/OneDrive failure modes),
#    leave active.md large and untouched and let the next invocation retry. Never trim away
#    content we failed to archive — on the SessionStart crash-recovery path there is no other
#    copy of it. We verify by size delta rather than the append's exit status, because a failed
#    redirection on a brace-group does not reliably surface as a non-zero status in git-bash.
if [ -e "$ARCHIVE" ] && [ ! -f "$ARCHIVE" ]; then
    echo "[trim-active-state] archive path $ARCHIVE is not a regular file — leaving active.md untrimmed" >&2
    exit 0
fi
ARCHIVE_BEFORE=0
[ -f "$ARCHIVE" ] && ARCHIVE_BEFORE=$(wc -c < "$ARCHIVE" 2>/dev/null | tr -d ' ')
{
    echo "## active.md trimmed $TS ($SIZE bytes)"
    cat "$STATE_FILE"
    echo ""
    echo "---"
} >> "$ARCHIVE" 2>/dev/null
ARCHIVE_AFTER=0
[ -f "$ARCHIVE" ] && ARCHIVE_AFTER=$(wc -c < "$ARCHIVE" 2>/dev/null | tr -d ' ')
# The append must have grown the archive by at least the full state-file size. If it grew by
# less (write failed, disk full, partial write), bail WITHOUT the destructive rewrite.
if [ "$(( ${ARCHIVE_AFTER:-0} - ${ARCHIVE_BEFORE:-0} ))" -lt "${SIZE:-0}" ] 2>/dev/null; then
    echo "[trim-active-state] archive append to $ARCHIVE failed/incomplete — leaving active.md untrimmed" >&2
    exit 0
fi

# 2. Preserve real STATUS fields if present (never the ">>>" blocks, never junk).
FEATURE=$(grep -m1 '^Feature:' "$STATE_FILE" 2>/dev/null)
TASK=$(grep -m1 '^Task:' "$STATE_FILE" 2>/dev/null)
# Newest START-HERE pointer = the first ">>>" line (pointers are single physical lines,
# newest-at-top, inserted below /STATUS).
NEWEST=$(grep -m1 '^>>>' "$STATE_FILE" 2>/dev/null)

# 3. Rewrite to the canonical skeleton: tiny STATUS + newest pointer BELOW /STATUS + the
#    seed shape's empty section headers (keeps the template's documented active.md UX).
{
    echo "<!-- STATUS -->"
    echo "${FEATURE:-Feature: (none)}"
    echo "${TASK:-Task: (idle)}"
    echo "<!-- /STATUS -->"
    echo ""
    [ -n "$NEWEST" ] && printf '%s\n\n' "$NEWEST"
    echo "## Current Task"
    echo "_No active task. Update this when starting work._"
    echo ""
    echo "## Progress"
    echo "- [ ]"
    echo ""
    echo "## Key Decisions"
    echo "_None yet._"
    echo ""
    echo "## Files Being Modified"
    echo "_None yet._"
    echo ""
    echo "## Next Steps"
    echo "_None yet._"
    echo ""
    echo "<!-- Older checkpoints archived append-only to $ARCHIVE (local, grep-able)."
    echo "     active.md is rewritten to this skeleton whenever it exceeds ${CAP_BYTES} bytes;"
    echo "     only the STATUS block + the single newest >>> pointer are carried forward. -->"
} > "$STATE_FILE.tmp.$$" 2>/dev/null && mv "$STATE_FILE.tmp.$$" "$STATE_FILE" 2>/dev/null

echo "[trim-active-state] active.md ${SIZE}B > ${CAP_BYTES}B cap -> trimmed to skeleton (STATUS + newest >>>); history in $ARCHIVE"
