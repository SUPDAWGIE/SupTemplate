# init.ps1 — PowerShell mirror of init.sh for Windows-native users.
# Substitutes [PLACEHOLDER] markers, seeds settings.local.json, prints next steps.
# Run from template root: pwsh ./init.ps1

$ErrorActionPreference = "Stop"

function Say($msg)  { Write-Host "[init] $msg" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "[warn] $msg" -ForegroundColor Yellow }
function Err($msg)  { Write-Host "[err] $msg"  -ForegroundColor Red }

function Prompt-Value {
    param([string]$Description, [string]$Default = "")
    if ($Default) {
        $raw = Read-Host "  $Description [$Default]"
        if ([string]::IsNullOrWhiteSpace($raw)) { return $Default }
        return $raw
    } else {
        return Read-Host "  $Description"
    }
}

function Replace-InFile {
    param([string]$Pattern, [string]$Replacement, [string]$Path)
    if (-not (Test-Path $Path)) { return }
    $content = Get-Content $Path -Raw -Encoding UTF8
    $new = $content.Replace($Pattern, $Replacement)
    if ($new -ne $content) {
        Set-Content -Path $Path -Value $new -Encoding UTF8 -NoNewline
    }
}

Write-Host ""
Write-Host "  SupTemplate -- First-Run Init" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path "template-version.txt")) {
    Err "Run this from the template root (where template-version.txt lives)."
    exit 1
}

$TemplateVersion = (Get-Content "template-version.txt" -ErrorAction SilentlyContinue) -join ""
if (-not $TemplateVersion) { $TemplateVersion = "unknown" }
Say "Template version: $TemplateVersion"
Write-Host ""

Say "Project identity"
$PROJECT_NAME        = Prompt-Value "Project name (short, e.g. 'Acme', 'MyApp')"
$PROJECT_DESCRIPTION = Prompt-Value "One-sentence description"

Say "Build & test"
$BUILD_COMMAND = Prompt-Value "Build command (blank if none)"
$TEST_COMMAND  = Prompt-Value "Test command (blank if none)"

Say "Language / logging"
$PRIMARY_LANGUAGE    = Prompt-Value "Primary language (e.g. TypeScript, Rust, Python)"
$LOG_CATEGORY_PREFIX = Prompt-Value "Log category prefix" $PROJECT_NAME

Say "Conventions (optional -- leave blank to skip)"
$SKILL_PREFIX = Prompt-Value "Skill name prefix (blank = no prefix)" "sup-"
$CLASS_PREFIX = Prompt-Value "Code identifier prefix (e.g. 'ACME'; blank = none)"

Write-Host ""
Say "Substituting placeholders..."

$targets = @()
$rootFiles = @("CLAUDE.md", "AGENTS.md", "README.md", "START_HERE.md", "CHANGELOG.md")
foreach ($f in $rootFiles) { if (Test-Path $f) { $targets += $f } }
foreach ($dir in @(".claude", "wiki", "memory", "docs", "extras")) {
    if (Test-Path $dir) {
        $targets += Get-ChildItem -Path $dir -Recurse -File |
            Where-Object { $_.Extension -in @(".md", ".sh", ".ps1", ".json", ".txt") -or $_.Name -like "*.example" } |
            ForEach-Object { $_.FullName }
    }
}

foreach ($t in $targets) {
    Replace-InFile -Pattern "[PROJECT_NAME]"        -Replacement $PROJECT_NAME        -Path $t
    Replace-InFile -Pattern "[PROJECT_DESCRIPTION]" -Replacement $PROJECT_DESCRIPTION -Path $t
    Replace-InFile -Pattern "[BUILD_COMMAND]"       -Replacement $BUILD_COMMAND       -Path $t
    Replace-InFile -Pattern "[TEST_COMMAND]"        -Replacement $TEST_COMMAND        -Path $t
    Replace-InFile -Pattern "[PRIMARY_LANGUAGE]"    -Replacement $PRIMARY_LANGUAGE    -Path $t
    Replace-InFile -Pattern "[LOG_CATEGORY_PREFIX]" -Replacement $LOG_CATEGORY_PREFIX -Path $t
    Replace-InFile -Pattern "[SKILL_PREFIX]"        -Replacement $SKILL_PREFIX        -Path $t
    Replace-InFile -Pattern "[CLASS_PREFIX]"        -Replacement $CLASS_PREFIX        -Path $t
}
Say "Substitutions complete."

Write-Host ""
if ((Test-Path ".claude/settings.local.json.example") -and -not (Test-Path ".claude/settings.local.json")) {
    Copy-Item ".claude/settings.local.json.example" ".claude/settings.local.json"
    Say "Seeded .claude/settings.local.json from example."
} else {
    Say ".claude/settings.local.json already exists or example missing. Skipping."
}

if (Test-Path "scripts/sync-agent-skills.ps1") {
    & powershell -NoProfile -ExecutionPolicy Bypass -File "scripts/sync-agent-skills.ps1" | Out-Null
    Say "Regenerated .agents/skills and .codex/agents."
}

Write-Host ""
Say "Init complete."
Write-Host ""
Write-Host "Next:"
Write-Host "  1. Review .claude/settings.json (permissions, hooks)"
Write-Host "  2. Optional: ./scripts/enable-extra.sh obsidian-plugin   # via Git Bash; or shadow-branch, mcp-servers, ask-vault, run-dashboard, claude-mods"
Write-Host "  3. Optional: set an output style -- inside Claude, run /output-style terse"
Write-Host "  4. Launch: claude"
Write-Host "  5. First commit (fresh repo, no parallel sessions yet): git add . ; git commit -m 'chore: initialize from SupTemplate v$TemplateVersion'"
Write-Host "     After that, commit by exact pathspec (.claude/critical-rules.txt)."
Write-Host ""
Write-Host "Sanity check: ./scripts/find-placeholders.sh (via Git Bash)"
Write-Host ""
