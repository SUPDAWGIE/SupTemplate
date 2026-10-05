#!/usr/bin/env bash
# sync-agent-skills.sh — keep the cross-client agent mirrors in step with the canonical .claude/ tree.
#
#   .claude/skills/          -> .agents/skills/        byte-for-byte mirror (Codex and other
#                                                      clients that read .agents/skills/)
#   .claude/agents/<name>.md -> .codex/agents/<name>.toml  generated Codex custom-agent definitions
#                                                      (name + description + body as instructions;
#                                                      files starting with '_' and README.md skipped)
#
# Usage:
#   scripts/sync-agent-skills.sh           # write the mirrors
#   scripts/sync-agent-skills.sh --check   # report drift only; exit 1 if anything differs
#
# Edit the canonical files only. Resolve a merge conflict under .agents/ or .codex/agents/ by
# resolving it in .claude/ and re-running this script. Twin: scripts/sync-agent-skills.ps1.

set -euo pipefail

CHECK=0
for arg in "$@"; do
    case "$arg" in
        --check) CHECK=1 ;;
        *) echo "Unknown argument: $arg" >&2; exit 64 ;;
    esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SRC_SKILLS=".claude/skills"
DST_SKILLS=".agents/skills"
SRC_AGENTS=".claude/agents"
DST_AGENTS=".codex/agents"

[ -d "$SRC_SKILLS" ] || { echo "Canonical skill directory missing: $SRC_SKILLS" >&2; exit 66; }

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# ---- build the expected mirrors in a staging directory -------------------------------------------
mkdir -p "$STAGE/skills" "$STAGE/agents"
(cd "$SRC_SKILLS" && find . -type f ! -path '*/__pycache__/*' -print) | while IFS= read -r rel; do
    rel="${rel#./}"
    mkdir -p "$STAGE/skills/$(dirname "$rel")"
    cp "$SRC_SKILLS/$rel" "$STAGE/skills/$rel"
done

toml_basic() {  # escape a value for a TOML basic string
    printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

if [ -d "$SRC_AGENTS" ]; then
    for md in "$SRC_AGENTS"/*.md; do
        [ -e "$md" ] || continue
        base="$(basename "$md" .md)"
        case "$base" in _*|README) continue ;; esac
        # Frontmatter = lines between the first two '---' lines; body = everything after.
        fm="$(awk 'NR==1 && /^---\r?$/ {f=1; next} f && /^---\r?$/ {exit} f {print}' "$md" | tr -d '\r')"
        body="$(awk 'c>=2 {print; next} /^---\r?$/ {c++}' "$md" | tr -d '\r')"
        name="$(printf '%s\n' "$fm" | sed -n 's/^name:[[:space:]]*//p' | head -1)"
        desc="$(printf '%s\n' "$fm" | sed -n 's/^description:[[:space:]]*//p' | head -1)"
        name="${name%\"}"; name="${name#\"}"
        case "$desc" in \"*\") desc="${desc#\"}"; desc="${desc%\"}"; desc="$(printf '%s' "$desc" | sed 's/\\"/"/g')" ;; esac
        [ -n "$name" ] || { echo "No name: in frontmatter of $md" >&2; exit 65; }
        if printf '%s' "$body" | grep -q "'''"; then
            echo "$md contains ''' which cannot go in a TOML literal string; reword it" >&2; exit 65
        fi
        # Drop leading blank lines of the body.
        body="$(printf '%s\n' "$body" | sed '/./,$!d')"
        {
            printf '# GENERATED from %s by scripts/sync-agent-skills.sh. Edit the source, then re-run.\n' "$md"
            printf 'name = "%s"\n' "$(toml_basic "$name")"
            printf 'description = "%s"\n' "$(toml_basic "$desc")"
            printf "developer_instructions = '''\n%s\n'''\n" "$body"
        } > "$STAGE/agents/$base.toml"
    done
fi

# ---- compare (and optionally write) --------------------------------------------------------------
DRIFT=0
compare_tree() {  # $1 = staged dir, $2 = live dir, $3 = label
    local staged="$1" live="$2" label="$3" rel
    while IFS= read -r rel; do
        rel="${rel#./}"
        if [ ! -f "$live/$rel" ]; then
            echo "MISSING $label/$rel"; DRIFT=1
            [ "$CHECK" -eq 1 ] || { mkdir -p "$live/$(dirname "$rel")"; cp "$staged/$rel" "$live/$rel"; }
        elif ! cmp -s "$staged/$rel" "$live/$rel"; then
            echo "CHANGED $label/$rel"; DRIFT=1
            [ "$CHECK" -eq 1 ] || cp "$staged/$rel" "$live/$rel"
        fi
    done < <(cd "$staged" && find . -type f -print | sort)
    if [ -d "$live" ]; then
        while IFS= read -r rel; do
            rel="${rel#./}"
            if [ ! -f "$staged/$rel" ]; then
                echo "EXTRA $label/$rel"; DRIFT=1
                [ "$CHECK" -eq 1 ] || rm -f -- "$live/$rel"
            fi
        done < <(cd "$live" && find . -type f ! -path '*/__pycache__/*' -print | sort)
        [ "$CHECK" -eq 1 ] || find "$live" -mindepth 1 -type d -empty -delete
    fi
}

[ "$CHECK" -eq 1 ] || mkdir -p "$DST_SKILLS" "$DST_AGENTS"
compare_tree "$STAGE/skills" "$DST_SKILLS" "$DST_SKILLS"
compare_tree "$STAGE/agents" "$DST_AGENTS" "$DST_AGENTS"

if [ "$CHECK" -eq 1 ]; then
    if [ "$DRIFT" -eq 0 ]; then echo "Agent mirrors are synchronized."; exit 0; fi
    echo "Agent mirrors drifted; run scripts/sync-agent-skills.sh"; exit 1
fi
echo "Agent mirrors synchronized."
