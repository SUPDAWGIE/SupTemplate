#!/usr/bin/env bash
# Forwarding shim -> the canonical file-history checkpoint hook.
#
# The real logic lives ONCE at ~/.claude/hooks/claude-checkpoint.sh so it can
# never drift between projects. Keep this file a tiny shim — DO NOT add logic
# here; edit the canonical instead.
#
# `exec` replaces this process with the canonical, inheriting stdin (the
# PreToolUse payload), the working directory (this project's root), and the
# environment (HOME). If the canonical is missing (e.g. a machine that hasn't
# set it up), exit 0 so a hook misconfiguration never blocks a tool call.
CANON="$HOME/.claude/hooks/claude-checkpoint.sh"
[ -f "$CANON" ] || exit 0
exec bash "$CANON" "$@"
