#!/usr/bin/env bash
# validate-skill-prefix.sh — PostToolUse(Edit|MultiEdit|Write) guard.
# Warns when a project skill's SKILL.md declares a name: that lacks the project's
# skill-name prefix. Projects that house-namespace their skills (so they stay
# distinct from built-in and plugin skills) set [SKILL_PREFIX]; this hook enforces it.
#
# [SKILL_PREFIX] is the optional prefix (e.g. "acme-"). When it is EMPTY — the
# template default — this hook is a NO-OP, so unprefixed template skills pass.
#
# Best-effort and non-fatal: any parsing trouble exits 0 (never blocks a legit edit).
# Only a confirmed missing prefix on a real SKILL.md exits 2 to surface the nudge.

set +e

PREFIX="[SKILL_PREFIX]"
# No-op when no prefix is configured. The guard sentinel is quote-split so init's
# placeholder substitution rewrites ONLY the assignment above, never this guard
# literal; otherwise a configured prefix would rewrite the guard to match itself
# and silently disable enforcement.
case "$PREFIX" in "["SKILL_PREFIX"]"|"") exit 0 ;; esac

payload="$(cat)"

# Pull the edited file path out of the PostToolUse payload (jq if available, grep fallback).
if command -v jq >/dev/null 2>&1; then
  fp="$(printf '%s' "$payload" | jq -r '.tool_input.file_path // empty' 2>/dev/null)"
else
  fp="$(printf '%s' "$payload" | grep -oE '"file_path"[[:space:]]*:[[:space:]]*"[^"]*"' 2>/dev/null | head -1 | sed -E 's/.*:[[:space:]]*"([^"]*)".*/\1/')"
fi

[ -z "${fp:-}" ] && exit 0

# Normalize Windows backslashes so the glob matches on either platform.
norm="${fp//\\//}"

# Only a project skill's SKILL.md is in scope (…/.claude/skills/<dir>/SKILL.md).
case "$norm" in
  */.claude/skills/*/SKILL.md|.claude/skills/*/SKILL.md) : ;;
  *) exit 0 ;;
esac

# First name: line in the frontmatter. Absent name: -> falls back to the dir name.
name_line="$(grep -m1 -E '^name:[[:space:]]*' "$fp" 2>/dev/null)"
[ -z "${name_line:-}" ] && exit 0

name_val="$(printf '%s' "$name_line" | sed -E 's/^name:[[:space:]]*//; s/[[:space:]]*$//')"
name_val="${name_val%\"}"; name_val="${name_val#\"}"
name_val="${name_val%\'}"; name_val="${name_val#\'}"

case "$name_val" in
  "${PREFIX}"*) exit 0 ;;
  "")           exit 0 ;;
  *)
    {
      echo "[skill-prefix] Project skill name '${name_val}' is missing the required '${PREFIX}' prefix."
      echo "All skills under .claude/skills/ are named ${PREFIX}<name> so they stay distinct from"
      echo "built-in and plugin skills. Rename the directory AND the name: field to '${PREFIX}${name_val}'."
    } >&2
    exit 2
    ;;
esac
