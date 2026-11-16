#Requires -Version 5.1
<#
.SYNOPSIS
  Install the discuss/plan/execute mode guard as Claude Code hooks (Windows
  PowerShell counterpart of install.sh).

.DESCRIPTION
  Writes ~/.claude/hooks/mode-guard/mode_guard.py and adds its UserPromptSubmit,
  Stop, PostToolUse, and PreToolUse entries to each settings file, leaving other
  settings and hooks untouched. An existing settings file is first copied to
  <file>.bak. Rerunning is idempotent. Restart running Claude Code sessions to
  load the hooks.

.EXAMPLE
  .\install.ps1                               # user settings: ~/.claude/settings.json
.EXAMPLE
  .\install.ps1 -Project                      # project settings: .\.claude\settings.json
.EXAMPLE
  .\install.ps1 path\to\settings.json [...]   # only the named settings file(s)
#>
param(
  [switch]$Project,
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Settings
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Resolve a real python.exe path; skips the Microsoft Store python3 alias stub.
function Find-Python {
  $ErrorActionPreference = 'Continue'  # a stub's stderr must not abort the probe
  foreach ($candidate in @(@('python3'), @('python'), @('py', '-3'))) {
    $cmd = Get-Command $candidate[0] -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) { continue }
    $extra = @($candidate | Select-Object -Skip 1)
    $exe = & $cmd.Source @extra -c 'import sys; print(sys.executable)' 2>$null
    if ($LASTEXITCODE -eq 0 -and $exe) { return "$exe".Trim() }
  }
  throw 'python3 is required'
}

$validateJson = @'
import json, sys
try:
    json.load(open(sys.argv[1], encoding='utf-8'))
except Exception:
    sys.exit(1)
'@

$python = Find-Python

if ($Project) {
  $Settings = @([IO.Path]::Combine((Get-Location).ProviderPath, '.claude', 'settings.json'))
} elseif (-not $Settings) {
  $Settings = @([IO.Path]::Combine($HOME, '.claude', 'settings.json'))
}

foreach ($file in $Settings) {
  if (Test-Path -LiteralPath $file -PathType Leaf) {
    $validateJson | & $python - $file
    if ($LASTEXITCODE -ne 0) {
      [Console]::Error.WriteLine("error: not valid JSON, left unchanged: $file")
      exit 1
    }
  }
}

foreach ($file in $Settings) {
  if (Test-Path -LiteralPath $file -PathType Leaf) {
    Copy-Item -LiteralPath $file -Destination "$file.bak" -Force
    Write-Host "backed up $file to $file.bak"
  }
  & $python (Join-Path $PSScriptRoot 'mode_guard.py') install --settings $file
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
