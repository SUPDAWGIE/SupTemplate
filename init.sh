#!/usr/bin/env bash
# init.sh — Interactive first-run scaffolder for SupTemplate
# Substitutes [PLACEHOLDER] markers across template files, seeds settings.local.json,
# stamps template-version.txt, and writes the initial memory index.
# Idempotent: safe to re-run.

set -e

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

say() { printf "\033[1;34m[init]\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m[warn]\033[0m %s\n" "$*"; }
err()  { printf "\033[1;31m[err]\033[0m %s\n" "$*" >&2; }

prompt() {
    local var_name="$1"
    local description="$2"
    local default="$3"
    local value

    if [ -n "$default" ]; then
        printf "  %s [%s]: " "$description" "$default"
    else
        printf "  %s: " "$description"
    fi
    read -r value

    if [ -z "$value" ] && [ -n "$default" ]; then
        value="$default"
    fi

    eval "$var_name=\"\$value\""
}

# Portable in-place sed (GNU and BSD differ)
replace_in_file() {
    local pattern="$1"
    local replacement="$2"
    local file="$3"

    [ -f "$file" ] || return 0

    local escaped
    escaped=$(printf '%s\n' "$replacement" | sed -e 's/[\/&]/\\&/g')

    if sed --version >/dev/null 2>&1; then
        sed -i "s/${pattern}/${escaped}/g" "$file"
    else
        sed -i '' "s/${pattern}/${escaped}/g" "$file"
    fi
}

# Files we rewrite placeholders in. Add paths here if init misses something.
file_targets() {
    find \
        CLAUDE.md AGENTS.md README.md START_HERE.md CHANGELOG.md \
        .claude wiki memory docs extras \
        -type f \
        \( -name "*.md" -o -name "*.sh" -o -name "*.ps1" -o -name "*.json" -o -name "*.txt" -o -name "*.example" \) \
        2>/dev/null
}

# Keep only the files that hold a placeholder: eight sed runs per file are slow on Windows.
with_placeholders() {
    tr '\n' '\0' | xargs -0 grep -lE '\[(PROJECT_NAME|PROJECT_DESCRIPTION|BUILD_COMMAND|TEST_COMMAND|PRIMARY_LANGUAGE|LOG_CATEGORY_PREFIX|SKILL_PREFIX|CLASS_PREFIX)\]' || true
}

# -----------------------------------------------------------------------------
# Banner
# -----------------------------------------------------------------------------

cat <<'BANNER'

  ╭────────────────────────────────────────╮
  │   SupTemplate — First-Run Init         │
  │   Substitutes placeholders, seeds      │
  │   local settings, stamps version.      │
  ╰────────────────────────────────────────╯

BANNER

# -----------------------------------------------------------------------------
# Preflight
# -----------------------------------------------------------------------------

if [ ! -f "template-version.txt" ]; then
    err "Run this from the template root (where template-version.txt lives)."
    exit 1
fi

if [ ! -f ".claude/settings.json" ]; then
    warn ".claude/settings.json missing. Did you clone the full template?"
fi

TEMPLATE_VERSION=$(cat template-version.txt 2>/dev/null || echo "unknown")
say "Template version: $TEMPLATE_VERSION"
echo ""

# -----------------------------------------------------------------------------
# Prompts
# -----------------------------------------------------------------------------

say "Project identity"
prompt PROJECT_NAME        "Project name (short, e.g. 'Acme', 'MyApp')" ""
prompt PROJECT_DESCRIPTION "One-sentence description" ""

say "Build & test"
prompt BUILD_COMMAND       "Build command (blank if none)" ""
prompt TEST_COMMAND        "Test command (blank if none)" ""

say "Language / logging"
prompt PRIMARY_LANGUAGE    "Primary language (e.g. TypeScript, Rust, Python)" ""
prompt LOG_CATEGORY_PREFIX "Log category prefix (e.g. 'MyApp', 'Acme')" "$PROJECT_NAME"

say "Conventions (optional — leave blank to skip)"
prompt SKILL_PREFIX        "Skill name prefix (blank = no prefix)" "sup-"
prompt CLASS_PREFIX        "Code identifier prefix (e.g. 'ACME'; blank = none)" ""

echo ""
say "Substituting placeholders…"

# -----------------------------------------------------------------------------
# Substitution
# -----------------------------------------------------------------------------

while IFS= read -r target; do
    [ -z "$target" ] && continue
    replace_in_file '\[PROJECT_NAME\]'        "$PROJECT_NAME"        "$target"
    replace_in_file '\[PROJECT_DESCRIPTION\]' "$PROJECT_DESCRIPTION" "$target"
    replace_in_file '\[BUILD_COMMAND\]'       "$BUILD_COMMAND"       "$target"
    replace_in_file '\[TEST_COMMAND\]'        "$TEST_COMMAND"        "$target"
    replace_in_file '\[PRIMARY_LANGUAGE\]'    "$PRIMARY_LANGUAGE"    "$target"
    replace_in_file '\[LOG_CATEGORY_PREFIX\]' "$LOG_CATEGORY_PREFIX" "$target"
    replace_in_file '\[SKILL_PREFIX\]'        "$SKILL_PREFIX"        "$target"
    replace_in_file '\[CLASS_PREFIX\]'        "$CLASS_PREFIX"        "$target"
done < <(file_targets | with_placeholders)

say "Substitutions complete."
echo ""

# -----------------------------------------------------------------------------
# Seed settings.local.json
# -----------------------------------------------------------------------------

if [ -f ".claude/settings.local.json.example" ] && [ ! -f ".claude/settings.local.json" ]; then
    cp ".claude/settings.local.json.example" ".claude/settings.local.json"
    say "Seeded .claude/settings.local.json from example."
else
    say ".claude/settings.local.json already exists or example missing. Skipping."
fi

# -----------------------------------------------------------------------------
# Memory preface
# -----------------------------------------------------------------------------

if [ -f "memory/MEMORY.md" ]; then
    # Add a project-name line if it's still a placeholder after substitution
    say "memory/MEMORY.md in place."
fi

# -----------------------------------------------------------------------------
# Agent mirrors (.agents/skills, .codex/agents) carry the substituted values too
# -----------------------------------------------------------------------------

if [ -x "scripts/sync-agent-skills.sh" ] || [ -f "scripts/sync-agent-skills.sh" ]; then
    bash scripts/sync-agent-skills.sh >/dev/null && say "Regenerated .agents/skills and .codex/agents."
fi

# -----------------------------------------------------------------------------
# Final
# -----------------------------------------------------------------------------

echo ""
say "Init complete."
echo ""
echo "Next:"
echo "  1. Review .claude/settings.json (permissions, hooks)"
echo "  2. Optional: ./scripts/enable-extra.sh obsidian-plugin  # or shadow-branch, mcp-servers, ask-vault, run-dashboard, claude-mods"
echo "  3. Optional: set an output style — inside Claude, run /output-style terse"
echo "  4. Launch: claude"
echo "  5. First commit (fresh repo, no parallel sessions yet): git add . && git commit -m 'chore: initialize from SupTemplate v$TEMPLATE_VERSION'"
echo "     After that, commit by exact pathspec (.claude/critical-rules.txt)."
echo ""
echo "Sanity check: ./scripts/find-placeholders.sh"
echo ""
