#Requires -Version 5.1
<#
.SYNOPSIS
  Install the desktop-session-id Claude Code mod (Windows PowerShell
  counterpart of install.sh).

.DESCRIPTION
  Copies mod/ to ~/.claude/mods/desktop-session-id/ and appends that folder to
  env.CLAUDE_CODE_PLUGIN_DIRS in the settings file, leaving other settings
  untouched. An existing settings file is first copied to <file>.bak.
  Rerunning is idempotent.

.EXAMPLE
  .\install.ps1                               # user settings: ~/.claude/settings.json
.EXAMPLE
  .\install.ps1 path\to\settings.json         # another user-level settings file
#>
param([string]$Settings = ([IO.Path]::Combine($HOME, '.claude', 'settings.json')))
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
$target = [IO.Path]::Combine($HOME, '.claude', 'mods', 'desktop-session-id')

if (Test-Path -LiteralPath $Settings -PathType Leaf) {
  $validateJson | & $python - $Settings
  if ($LASTEXITCODE -ne 0) {
    [Console]::Error.WriteLine("error: not valid JSON, left unchanged: $Settings")
    exit 1
  }
}

if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'mod') -Destination $target -Recurse
Write-Host "installed $target"

if (Test-Path -LiteralPath $Settings -PathType Leaf) {
  Copy-Item -LiteralPath $Settings -Destination "$Settings.bak" -Force
  Write-Host "backed up $Settings to $Settings.bak"
}
$dir = Split-Path -Parent $Settings
if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }

$addPluginDir = @'
import json, os, sys
path, folder = sys.argv[1], sys.argv[2]
data = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
env = data.setdefault('env', {})
dirs = [d for d in env.get('CLAUDE_CODE_PLUGIN_DIRS', '').split(os.pathsep) if d]
if folder not in dirs:
    dirs.append(folder)
env['CLAUDE_CODE_PLUGIN_DIRS'] = os.pathsep.join(dirs)
with open(path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write('\n')
'@
$addPluginDir | & $python - $Settings $target
if ($LASTEXITCODE -ne 0) { Write-Error "failed to update $Settings" }
Write-Host "set env.CLAUDE_CODE_PLUGIN_DIRS in $Settings"
