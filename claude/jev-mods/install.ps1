#Requires -Version 5.1
<#
.SYNOPSIS
  Install the Jev Claude Code mods (jev-find, jev-skill-picker, jev-logs,
  jev-next, jev-test). Windows PowerShell counterpart of install.sh.

.DESCRIPTION
  Copies each mods/<name>/ to ~/.claude/mods/<name>/ and appends that folder to
  env.CLAUDE_CODE_PLUGIN_DIRS, leaving other settings untouched. Stores
  TYPESAFE_API_KEY in the same env block: taken from the environment, else
  asked for with hidden input; never printed. An existing settings file is
  first copied to <file>.bak. Rerunning is idempotent.

.EXAMPLE
  .\install.ps1                                   # every mod, ~/.claude/settings.json
.EXAMPLE
  .\install.ps1 -Only jev-find,jev-next           # a subset
.EXAMPLE
  .\install.ps1 -Settings path\to\settings.json   # another user-level settings file
.EXAMPLE
  .\install.ps1 -Uninstall [-Only ...]            # remove them again
#>
param(
  [string[]]$Only = @('jev-find', 'jev-skill-picker', 'jev-logs', 'jev-next', 'jev-test'),
  [string]$Settings = ([IO.Path]::Combine($HOME, '.claude', 'settings.json')),
  [switch]$Uninstall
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

$python = Find-Python
$modsSrc = Join-Path $PSScriptRoot 'mods'
$modsRoot = [IO.Path]::Combine($HOME, '.claude', 'mods')
$names = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })

foreach ($name in $names) {
  if (-not (Test-Path -LiteralPath (Join-Path $modsSrc $name) -PathType Container)) {
    [Console]::Error.WriteLine("error: no mod named $name in $modsSrc")
    exit 2
  }
}

$validateJson = @'
import json, sys
try:
    json.load(open(sys.argv[1], encoding='utf-8'))
except Exception:
    sys.exit(1)
'@
if (Test-Path -LiteralPath $Settings -PathType Leaf) {
  $validateJson | & $python - $Settings
  if ($LASTEXITCODE -ne 0) {
    [Console]::Error.WriteLine("error: not valid JSON, left unchanged: $Settings")
    exit 1
  }
}

$hasKey = @'
import json, os, sys
p = sys.argv[1]
sys.exit(0 if os.path.exists(p) and json.load(open(p, encoding='utf-8')).get('env', {}).get('TYPESAFE_API_KEY') else 1)
'@
$key = ''
if (-not $Uninstall) {
  $hasKey | & $python - $Settings
  if ($LASTEXITCODE -ne 0) {
    if ($env:TYPESAFE_API_KEY) {
      $key = $env:TYPESAFE_API_KEY
    } elseif (-not [Console]::IsInputRedirected) {
      $secure = Read-Host -AsSecureString -Prompt 'TypeSafe API key (input hidden, Enter to skip)'
      $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
      try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
      finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    }
    if (-not $key) {
      [Console]::Error.WriteLine('warning: no TYPESAFE_API_KEY; the mods load but skip their Jev calls until it is set')
    }
  }
}

foreach ($name in $names) {
  $target = Join-Path $modsRoot $name
  if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
  if (-not $Uninstall) {
    New-Item -ItemType Directory -Force -Path $modsRoot | Out-Null
    Copy-Item -LiteralPath (Join-Path $modsSrc $name) -Destination $target -Recurse
    Write-Host "installed $target"
  } else {
    Write-Host "removed $target"
  }
}

if (Test-Path -LiteralPath $Settings -PathType Leaf) {
  Copy-Item -LiteralPath $Settings -Destination "$Settings.bak" -Force
  Write-Host "backed up $Settings to $Settings.bak"
}
$dir = Split-Path -Parent $Settings
if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }

$updateSettings = @'
import json, os, sys
path, uninstall, root, *names = sys.argv[1:]
data = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
env = data.setdefault('env', {})
dirs = [d for d in env.get('CLAUDE_CODE_PLUGIN_DIRS', '').split(os.pathsep) if d]
for name in names:
    folder = os.path.join(root, name)
    if uninstall == '1':
        dirs = [d for d in dirs if d != folder]
    elif folder not in dirs:
        dirs.append(folder)
if dirs:
    env['CLAUDE_CODE_PLUGIN_DIRS'] = os.pathsep.join(dirs)
else:
    env.pop('CLAUDE_CODE_PLUGIN_DIRS', None)
if os.environ.get('JEV_KEY'):
    env['TYPESAFE_API_KEY'] = os.environ['JEV_KEY']
with open(path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write('\n')
'@
# The key reaches python through the environment, never through argv.
$env:JEV_KEY = $key
try {
  $updateSettings | & $python - $Settings $(if ($Uninstall) { '1' } else { '0' }) $modsRoot @names
  $status = $LASTEXITCODE
} finally {
  Remove-Item Env:JEV_KEY -ErrorAction SilentlyContinue
}
if ($status -ne 0) { Write-Error "failed to update $Settings" }
Write-Host "updated env.CLAUDE_CODE_PLUGIN_DIRS in $Settings"
if (-not $Uninstall) { Write-Host 'start a new Claude Code session to load the mods' }
