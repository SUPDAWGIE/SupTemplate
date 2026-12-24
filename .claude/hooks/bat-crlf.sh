#!/usr/bin/env bash
# bat-crlf.sh — PostToolUse(Edit|MultiEdit|Write). Runs scripts/bat_crlf_hook.py when the
# edited file is a .bat/.cmd. Silent no-op for every other file and when no Python works.
INPUT=$(cat)
shopt -s nocasematch
[[ "$INPUT" == *'.bat"'* || "$INPUT" == *'.cmd"'* ]] || exit 0
for PY in python3 python py; do
    # `command -v` is not enough: the Windows Store `python3` stub exists but cannot run.
    "$PY" -c '' >/dev/null 2>&1 || continue
    printf '%s' "$INPUT" | "$PY" "$(dirname "$0")/../../scripts/bat_crlf_hook.py"
    exit 0
done
exit 0
