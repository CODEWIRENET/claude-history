<#
.SYNOPSIS
  init.ps1 — bootstrap version control for the user's .claude folder (Windows).

.DESCRIPTION
  Used by the claude-history skill. Mirrors init.sh.
  Steps:
    1. Detect Claude home (CLAUDE_HOME env > %USERPROFILE%\.claude > $HOME\.claude)
    2. Refuse if already a git repo
    3. Install templates\claude.gitignore as .gitignore (merging with any existing)
    4. Run secret_scanner.py against ALL files
    5. git init -b main && initial commit
#>

$ErrorActionPreference = 'Stop'

$SkillDir = Split-Path -Parent (Split-Path -Parent $PSCommandPath)

# Detect Claude home
if ($env:CLAUDE_HOME) {
    $ClaudeDir = $env:CLAUDE_HOME
}
elseif (Test-Path "$env:USERPROFILE\.claude") {
    $ClaudeDir = "$env:USERPROFILE\.claude"
}
elseif ($env:HOME -and (Test-Path "$env:HOME\.claude")) {
    $ClaudeDir = "$env:HOME\.claude"
}
else {
    Write-Error "No .claude directory found. Set CLAUDE_HOME or ensure %USERPROFILE%\.claude exists."
    exit 2
}

Write-Host "Claude home: $ClaudeDir"

if (Test-Path "$ClaudeDir\.git") {
    Write-Error "$ClaudeDir is already a git repo. Use 'commit' instead of 'init'."
    exit 2
}

# Install / merge .gitignore
$Template = "$SkillDir\templates\claude.gitignore"
$Target = "$ClaudeDir\.gitignore"

if (Test-Path $Target) {
    Write-Host "Merging existing .gitignore with template..."
    $existing = Get-Content $Target
    $tmpl = Get-Content $Template
    $merged = @($existing) + @("", "# -- Added by claude-history --") + @($tmpl) | Select-Object -Unique
    Set-Content -Path $Target -Value $merged
}
else {
    Copy-Item $Template $Target
    Write-Host "Installed default .gitignore"
}

# Pre-init secret scan
Write-Host ""
Write-Host "Scanning $ClaudeDir for existing secrets..."

Push-Location $ClaudeDir
try {
    $files = Get-ChildItem -Recurse -File | Where-Object {
        $_.FullName -notmatch '\\\.git\\' -and
        $_.FullName -notmatch '\\(logs|cache|sessions|keys|tokens)\\' -and
        $_.Name -notmatch '\.(log|tmp|pem|key)$' -and
        $_.Name -ne 'settings.local.json' -and
        $_.Name -notmatch '\.env'
    }

    $python = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' }
              elseif (Get-Command python3 -ErrorAction SilentlyContinue) { 'python3' }
              else { Write-Error 'Python not found in PATH'; exit 2 }

    if ($files.Count -gt 0) {
        & $python "$SkillDir\scripts\secret_scanner.py" @($files.FullName)
        if ($LASTEXITCODE -ne 0) {
            Write-Error "Secrets found — aborting init."
            exit 1
        }
    }

    git init -b main
    git add .
    git commit -m "chore: initial snapshot of .claude state - Claude"

    Write-Host ""
    Write-Host "Done. $ClaudeDir is now under git."
    Write-Host "Next: 'claude-history commit `"...`"' to snapshot future changes."
}
finally {
    Pop-Location
}
