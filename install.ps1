param(
    [ValidateSet("link", "copy", "uninstall")]
    [string]$Mode = "copy"
)

$ErrorActionPreference = "Stop"
$SkillName = "space-card"
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Definition

$HostDirs = @(
    (Join-Path $HOME ".agents\skills"),
    (Join-Path $HOME ".codex\skills"),
    (Join-Path $HOME ".workbuddy\skills"),
    (Join-Path $HOME ".claude\skills")
)

Write-Host "=== SPACE CARD Skill Installer ($Mode) ==="

foreach ($ParentDir in $HostDirs) {
    $TargetDir = Join-Path $ParentDir $SkillName
    if ($Mode -eq "uninstall") {
        if (Test-Path $TargetDir) {
            Remove-Item -Recurse -Force $TargetDir
            Write-Host "[REMOVED] $TargetDir"
        }
        continue
    }

    if (-not (Test-Path $ParentDir)) {
        New-Item -ItemType Directory -Force -Path $ParentDir | Out-Null
    }
    if (Test-Path $TargetDir) {
        Remove-Item -Recurse -Force $TargetDir
    }

    if ($Mode -eq "link") {
        New-Item -ItemType SymbolicLink -Path $TargetDir -Target $RepoDir | Out-Null
        Write-Host "[LINKED]  $TargetDir -> $RepoDir"
    } else {
        New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
        foreach ($Item in @("SKILL.md", "scripts", "references", "examples", "config.example.json", "requirements.txt")) {
            Copy-Item -Recurse -Force (Join-Path $RepoDir $Item) (Join-Path $TargetDir $Item)
        }
        Write-Host "[COPIED]  $TargetDir"
    }
}

Write-Host "=== Done. Skill '$SkillName' is ready across Gemini/Antigravity, Codex/GPT, WorkBuddy, and Claude Code. ==="
