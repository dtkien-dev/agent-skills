#Requires -Version 5.1
<#
.SYNOPSIS
  Install the Claude Code status line (Windows PowerShell counterpart of install.sh).

.DESCRIPTION
  Copies statusline.py to ~/.claude/statusline/statusline.py and sets the
  statusLine key in each settings file, leaving other settings untouched. An
  existing settings file is first copied to <file>.bak. Rerunning is idempotent.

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
$target = [IO.Path]::Combine($HOME, '.claude', 'statusline', 'statusline.py')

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

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'statusline.py') -Destination $target -Force
Write-Host "installed $target"

# Claude Code runs the command through a shell; quoted forward-slash paths
# survive Git Bash as well as cmd.
$command = '"{0}" "{1}"' -f ($python -replace '\\', '/'), ($target -replace '\\', '/')

$setStatusLine = @'
import json, os, sys
path, command = sys.argv[1], os.environ['STATUSLINE_COMMAND']
data = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
data['statusLine'] = {'type': 'command', 'command': command}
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
  # The command goes through an environment variable: Windows PowerShell 5.1
  # strips embedded double quotes from native command arguments.
  $env:STATUSLINE_COMMAND = $command
  $setStatusLine | & $python - $file
  $status = $LASTEXITCODE
  Remove-Item Env:STATUSLINE_COMMAND
  if ($status -ne 0) { Write-Error "failed to update $file" }
  Write-Host "set statusLine in $file"
}
