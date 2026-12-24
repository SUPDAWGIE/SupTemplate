# sync-agent-skills.ps1 - Windows twin of scripts/sync-agent-skills.sh (same outputs, same --check).
#
#   .claude/skills/          -> .agents/skills/            byte-for-byte mirror
#   .claude/agents/<name>.md -> .codex/agents/<name>.toml  generated Codex custom agents
#                                                          ('_*' files and README.md skipped)
#
# Usage:  ./scripts/sync-agent-skills.ps1 [--check]
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$ErrorActionPreference = "Stop"

$unexpected = @($Arguments | Where-Object { $_ -and $_ -ne "--check" })
if ($unexpected.Count -gt 0) { throw "Unknown argument(s): $($unexpected -join ', ')" }
$Check = $Arguments -contains "--check"

$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$srcSkills = Join-Path $root ".claude\skills"
$dstSkills = Join-Path $root ".agents\skills"
$srcAgents = Join-Path $root ".claude\agents"
$dstAgents = Join-Path $root ".codex\agents"
$utf8 = [System.Text.UTF8Encoding]::new($false)

if (-not (Test-Path -LiteralPath $srcSkills -PathType Container)) {
    throw "Canonical skill directory does not exist: $srcSkills"
}

function Get-RelativeFileMap([string]$Root) {
    $map = [System.Collections.Generic.Dictionary[string, string]]::new([System.StringComparer]::Ordinal)
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) { return $map }
    foreach ($file in Get-ChildItem -LiteralPath $Root -Recurse -File) {
        if ($file.FullName -match '[\\/]__pycache__[\\/]') { continue }
        $rel = $file.FullName.Substring($Root.Length).TrimStart([char[]]"\/").Replace("\", "/")
        $map.Add($rel, $file.FullName)
    }
    return $map
}

function Get-Bytes([string]$Path) { return [System.IO.File]::ReadAllBytes($Path) }

function Test-BytesEqual([byte[]]$A, [byte[]]$B) {
    if ($A.Length -ne $B.Length) { return $false }
    for ($i = 0; $i -lt $A.Length; $i++) { if ($A[$i] -ne $B[$i]) { return $false } }
    return $true
}

function ConvertTo-TomlBasic([string]$Value) { return $Value.Replace('\', '\\').Replace('"', '\"') }

# Expected content per mirror, keyed by relative path: byte[]
$expectedSkills = [System.Collections.Generic.Dictionary[string, byte[]]]::new([System.StringComparer]::Ordinal)
$srcMap = Get-RelativeFileMap $srcSkills
foreach ($rel in $srcMap.Keys) { $expectedSkills[$rel] = Get-Bytes $srcMap[$rel] }

$expectedAgents = [System.Collections.Generic.Dictionary[string, byte[]]]::new([System.StringComparer]::Ordinal)
if (Test-Path -LiteralPath $srcAgents -PathType Container) {
    foreach ($md in Get-ChildItem -LiteralPath $srcAgents -Filter *.md -File) {
        $base = [System.IO.Path]::GetFileNameWithoutExtension($md.Name)
        if ($base.StartsWith("_") -or $base -eq "README") { continue }
        $lines = [System.IO.File]::ReadAllText($md.FullName, $utf8).Replace("`r", "").Split("`n")
        if ($lines.Count -lt 3 -or $lines[0] -ne "---") { throw "No frontmatter in $($md.FullName)" }
        $end = [Array]::IndexOf($lines, "---", 1)
        if ($end -lt 0) { throw "Unterminated frontmatter in $($md.FullName)" }
        $fm = $lines[1..($end - 1)]
        $name = ($fm | Where-Object { $_ -match '^name:' } | Select-Object -First 1) -replace '^name:\s*', ''
        $desc = ($fm | Where-Object { $_ -match '^description:' } | Select-Object -First 1) -replace '^description:\s*', ''
        $name = $name.Trim('"')
        if ($desc.Length -ge 2 -and $desc.StartsWith('"') -and $desc.EndsWith('"')) {
            $desc = $desc.Substring(1, $desc.Length - 2).Replace('\"', '"')
        }
        if (-not $name) { throw "No name: in frontmatter of $($md.FullName)" }
        $relMd = ".claude/agents/$($md.Name)"
        $text = "# GENERATED from $relMd by scripts/sync-agent-skills.sh. Edit the source, then re-run.`n" +
            "name = `"$(ConvertTo-TomlBasic $name)`"`n" +
            "description = `"$(ConvertTo-TomlBasic $desc)`"`n" +
            "developer_instructions = '''`n" +
            "Read and follow the role in $relMd first. Its frontmatter applies to Claude Code only.`n" +
            "Follow AGENTS.md and CLAUDE.md, and read the scoped rules for your outputs before writing.`n" +
            "Use only the inputs the dispatch and the role allow. Return further review needs to the parent.`n" +
            "'''`n"
        $expectedAgents["$base.toml"] = $utf8.GetBytes($text)
    }
}

$script:drift = 0
function Sync-Tree($Expected, [string]$Live, [string]$Label) {
    $liveMap = Get-RelativeFileMap $Live
    foreach ($rel in ($Expected.Keys | Sort-Object)) {
        $dest = Join-Path $Live $rel
        if (-not $liveMap.ContainsKey($rel)) {
            Write-Output "MISSING $Label/$rel"; $script:drift = 1
        } elseif (-not (Test-BytesEqual $Expected[$rel] (Get-Bytes $liveMap[$rel]))) {
            Write-Output "CHANGED $Label/$rel"; $script:drift = 1
        } else { continue }
        if (-not $Check) {
            New-Item -ItemType Directory -Path (Split-Path -Parent $dest) -Force | Out-Null
            [System.IO.File]::WriteAllBytes($dest, $Expected[$rel])
        }
    }
    foreach ($rel in ($liveMap.Keys | Sort-Object)) {
        if (-not $Expected.ContainsKey($rel)) {
            Write-Output "EXTRA $Label/$rel"; $script:drift = 1
            if (-not $Check) { Remove-Item -LiteralPath $liveMap[$rel] -Force }
        }
    }
    if (-not $Check -and (Test-Path -LiteralPath $Live)) {
        Get-ChildItem -LiteralPath $Live -Recurse -Directory |
            Sort-Object { $_.FullName.Length } -Descending |
            Where-Object { -not (Get-ChildItem -LiteralPath $_.FullName -Force) } |
            Remove-Item -Force
    }
}

Sync-Tree $expectedSkills $dstSkills ".agents/skills"
Sync-Tree $expectedAgents $dstAgents ".codex/agents"

if ($Check) {
    if ($script:drift -eq 0) { Write-Output "Agent mirrors are synchronized."; exit 0 }
    Write-Output "Agent mirrors drifted; run scripts/sync-agent-skills.ps1"; exit 1
}
Write-Output "Agent mirrors synchronized."
exit 0
