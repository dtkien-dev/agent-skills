#Requires -Version 5.1
<#
.SYNOPSIS
  Install the discuss/plan/execute mode guard as kiro-cli agent hooks (Windows
  PowerShell counterpart of install.sh).

.DESCRIPTION
  Writes ~/.kiro/hooks/mode-guard/mode_guard.py and one ~/.kiro/hooks/mode-guard-*.cmd
  wrapper per hook, then appends the wrappers to each named agent file's hooks,
  leaving other hooks untouched. Without arguments it hooks
  ~/.kiro/agents/default.json if that file exists, and otherwise writes only the
  hook files. -Crew also adds the wrappers to agent.kiro_hooks in
  ~/.kiro/crew/config.json, because Kiro Crew auto-imports only *.sh wrappers.
  Every file to be changed is first copied to <file>.bak. Rerunning is idempotent.

.EXAMPLE
  .\install.ps1                               # Kiro CLI default agent, when it exists
.EXAMPLE
  .\install.ps1 -Crew                         # Kiro Crew: ~/.kiro/crew/config.json
.EXAMPLE
  .\install.ps1 path\to\agent.json [...]      # only the named agent file(s)
#>
param(
  [switch]$Crew,
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Agents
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
    json.load(open(sys.argv[1], encoding='utf-8-sig'))
except Exception:
    sys.exit(1)
'@

$python = Find-Python
$kiroHome = [IO.Path]::Combine($HOME, '.kiro')
$crewConfig = [IO.Path]::Combine($kiroHome, 'crew', 'config.json')

if (-not $Agents) {
  $Agents = @()
  $defaultAgent = [IO.Path]::Combine($kiroHome, 'agents', 'default.json')
  if (Test-Path -LiteralPath $defaultAgent -PathType Leaf) {
    $Agents = @($defaultAgent)
  } elseif (-not $Crew) {
    [Console]::Error.WriteLine("note: $defaultAgent not found; installing the hook files only.")
    [Console]::Error.WriteLine('      Rerun with -Crew for Kiro Crew, or with the agent file to hook: .\install.ps1 path\to\agent.json')
  }
}

$files = @($Agents)
if ($Crew) { $files += $crewConfig }
foreach ($file in $files) {
  if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
    [Console]::Error.WriteLine("error: file not found: $file")
    exit 1
  }
  $validateJson | & $python - $file
  if ($LASTEXITCODE -ne 0) {
    [Console]::Error.WriteLine("error: not valid JSON, left unchanged: $file")
    exit 1
  }
}

foreach ($file in $files) {
  Copy-Item -LiteralPath $file -Destination "$file.bak" -Force
  Write-Host "backed up $file to $file.bak"
}

$installArgs = @('install')
foreach ($agent in $Agents) { $installArgs += @('--agent', $agent) }
if ($Crew) { $installArgs += @('--crew-config', $crewConfig) }
& $python (Join-Path $PSScriptRoot 'mode_guard.py') @installArgs
exit $LASTEXITCODE
