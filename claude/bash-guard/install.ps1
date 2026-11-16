#Requires -Version 5.1
<#
.SYNOPSIS
  Install the Bash guard hooks (Windows PowerShell counterpart of install.sh).

.DESCRIPTION
  Copies kill_guard.py and rm_guard.py to ~/.claude/hooks/bash-guard/ and adds
  one PreToolUse entry (matcher Bash|PowerShell) running both to each settings file,
  leaving other settings and hooks untouched. An existing settings file is
  first copied to <file>.bak. Rerunning is idempotent.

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
$targetDir = [IO.Path]::Combine($HOME, '.claude', 'hooks', 'bash-guard')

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

New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
foreach ($name in @('kill_guard.py', 'rm_guard.py')) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $targetDir $name) -Force
}
Write-Host "installed kill_guard.py and rm_guard.py to $targetDir"

$addHook = @'
import json, os, sys
path = sys.argv[1]
python, target_dir = os.environ['BASH_GUARD_PYTHON'], os.environ['BASH_GUARD_DIR']
data = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
entries = data.setdefault('hooks', {}).setdefault('PreToolUse', [])
present = {h.get('command', '') for e in entries for h in e.get('hooks', [])}
missing = [s for s in ('kill_guard.py', 'rm_guard.py') if not any(s in c for c in present)]
if missing:
    # Quoted forward-slash paths survive Git Bash as well as cmd.
    entries.append({'matcher': 'Bash|PowerShell', 'hooks': [
        {'type': 'command', 'command': '"{0}" "{1}/{2}"'.format(python, target_dir, s), 'timeout': 10}
        for s in missing]})
with open(path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write('\n')
'@

foreach ($file in $Settings) {
  if (Test-Path -LiteralPath $file -PathType Leaf) {
    Copy-Item -LiteralPath $file -Destination "$file.bak" -Force
    Write-Host "backed up $file to $file.bak"
  }
  $dir = Split-Path -Parent $file
  if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
  # Values go through environment variables: Windows PowerShell 5.1 strips
  # embedded double quotes from native command arguments.
  $env:BASH_GUARD_PYTHON = $python -replace '\\', '/'
  $env:BASH_GUARD_DIR = $targetDir -replace '\\', '/'
  $addHook | & $python - $file
  $status = $LASTEXITCODE
  Remove-Item Env:BASH_GUARD_PYTHON, Env:BASH_GUARD_DIR
  if ($status -ne 0) { Write-Error "failed to update $file" }
  Write-Host "added PreToolUse Bash|PowerShell hooks to $file"
}
