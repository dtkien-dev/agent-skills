#Requires -Version 5.1
<#
.SYNOPSIS
  sync-claude-skill.ps1 - Windows PowerShell counterpart of sync-claude-skill.sh:
  sync the Claude Code skills under claude/ in this repository into
  ~/.claude/skills/<name>/.

.DESCRIPTION
  Source of truth: <repo>/claude/<name>/ and the portable <repo>/skills/<name>/
                    (this repository; claude/ wins when both hold the same name)
  Destination:      ~/.claude/skills/<name>/  (override with CLAUDE_SKILLS_DEST)

  The sync is one-way and source-wins: repository files overwrite their
  destination copies, while destination-only files are left untouched. The
  mode-guard hooks under claude/mode-guard/ are not a skill; install them with
  claude/mode-guard/install.ps1. No rsync is needed.

  Syncing interactive-test also adds an allow rule for its key-listing script
  to ~/.claude/settings.json (override with CLAUDE_SETTINGS_FILE), backing up
  an existing file to settings.json.bak first.

.EXAMPLE
  .\scripts\sync-claude-skill.ps1               # sync every skill under claude/ and skills/
.EXAMPLE
  .\scripts\sync-claude-skill.ps1 discuss plan  # sync only the named skill(s)
#>
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Names)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$srcRoots = @((Join-Path $repoRoot 'claude'), (Join-Path $repoRoot 'skills'))
$destRoot = if ($env:CLAUDE_SKILLS_DEST) { $env:CLAUDE_SKILLS_DEST } else { [IO.Path]::Combine($HOME, '.claude', 'skills') }
$excludeNames = @('.git', '.serena', '.DS_Store', '__pycache__')

foreach ($root in $srcRoots) {
  if (-not (Test-Path -LiteralPath $root -PathType Container)) {
    Write-Error "source directory not found: $root"
  }
}

function Test-Excluded([string]$rel) {
  foreach ($part in $rel -split '[\\/]') {
    if ($excludeNames -contains $part -or $part -like '*.pyc') { return $true }
  }
  return $false
}

# Relative paths of every non-excluded file under $dir.
function Get-RelativeFiles([string]$dir) {
  if (-not (Test-Path -LiteralPath $dir -PathType Container)) { return @() }
  $full = (Resolve-Path -LiteralPath $dir).ProviderPath.TrimEnd('\', '/')
  @(Get-ChildItem -LiteralPath $full -Recurse -File -Force | ForEach-Object {
      $rel = $_.FullName.Substring($full.Length).TrimStart('\', '/')
      if (-not (Test-Excluded $rel)) { $rel }
    })
}

# Discover every skill: a direct child of claude/ or skills/ containing a
# SKILL.md. Roots are scanned in order, so a claude/<name> skill wins over a
# portable skills/<name> skill of the same name.
$available = [ordered]@{}
foreach ($root in $srcRoots) {
  foreach ($dir in Get-ChildItem -LiteralPath $root -Directory | Sort-Object Name) {
    if ((Test-Path -LiteralPath (Join-Path $dir.FullName 'SKILL.md') -PathType Leaf) -and -not $available.Contains($dir.Name)) {
      $available[$dir.Name] = $dir.FullName
    }
  }
}

if ($available.Count -eq 0) {
  Write-Error "no skill directories with a SKILL.md found under $($srcRoots -join ' ')"
}

# Resolve the requested skill list, validating all names before copying
# anything - an invalid name must not leave a partially synced selection.
if (-not $Names) {
  $selected = @($available.Keys)
} else {
  $invalid = @($Names | Where-Object { -not $available.Contains($_) })
  if ($invalid.Count -gt 0) {
    [Console]::Error.WriteLine("error: unknown skill name(s): $($invalid -join ' ')")
    [Console]::Error.WriteLine("available skills: $(@($available.Keys) -join ' ')")
    exit 1
  }
  $selected = $Names
}

New-Item -ItemType Directory -Force -Path $destRoot | Out-Null

Write-Host "Syncing $($selected.Count) skill(s) from $($srcRoots -join ' ') to $destRoot"

foreach ($name in $selected) {
  $src = $available[$name]
  $dest = Join-Path $destRoot $name
  Write-Host "  - $name ($($src.Substring($repoRoot.Length).TrimStart('\', '/')))"
  # A bundled CLI build left from older sources would otherwise keep running; drop it so the skill rebuilds.
  $build = Join-Path (Join-Path $dest 'cli') 'target'
  if (Test-Path -LiteralPath $build -PathType Container) { Remove-Item -LiteralPath $build -Recurse -Force }
  foreach ($rel in Get-RelativeFiles $src) {
    $target = Join-Path $dest $rel
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
    Copy-Item -LiteralPath (Join-Path $src $rel) -Destination $target -Force
  }
}

# interactive-test lists secret key names through a bundled script; allow that
# exact command in the user settings so auto mode does not block it.
if ($selected -contains 'interactive-test') {
  $settings = if ($env:CLAUDE_SETTINGS_FILE) { $env:CLAUDE_SETTINGS_FILE } else { [IO.Path]::Combine($HOME, '.claude', 'settings.json') }
  $python = @('python3', 'python', 'py') | Where-Object { Get-Command $_ -ErrorAction SilentlyContinue } | Select-Object -First 1
  $script = Join-Path (Resolve-Path -LiteralPath $destRoot).ProviderPath 'interactive-test/scripts/list_secret_keys.py'
  $rule = "Bash($python ${script}:*)"
  if (-not $python) {
    [Console]::Error.WriteLine("warning: python not found; add this allow rule to ${settings} yourself: $rule")
  } else {
    $data = [pscustomobject]@{}
    $valid = $true
    if (Test-Path -LiteralPath $settings -PathType Leaf) {
      try { $data = Get-Content -LiteralPath $settings -Raw | ConvertFrom-Json } catch { $valid = $false }
    }
    if (-not $valid) {
      [Console]::Error.WriteLine("warning: not valid JSON, left unchanged: $settings")
    } else {
      if (-not $data.PSObject.Properties['permissions']) { $data | Add-Member -NotePropertyName permissions -NotePropertyValue ([pscustomobject]@{}) }
      if (-not $data.permissions.PSObject.Properties['allow']) { $data.permissions | Add-Member -NotePropertyName allow -NotePropertyValue @() }
      if (@($data.permissions.allow) -contains $rule) {
        Write-Host "Permission already present in $settings"
      } else {
        if (Test-Path -LiteralPath $settings -PathType Leaf) { Copy-Item -LiteralPath $settings -Destination "$settings.bak" -Force }
        $data.permissions.allow = @($data.permissions.allow) + $rule
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $settings) | Out-Null
        [IO.File]::WriteAllText($settings, ($data | ConvertTo-Json -Depth 32) + "`n")
        Write-Host "Added permission to ${settings}: $rule"
      }
    }
  }
}

Write-Host 'Done. Verifying no drift for the synced skill(s)...'

$driftFound = $false
foreach ($name in $selected) {
  $src = $available[$name]
  $dest = Join-Path $destRoot $name
  $srcFiles = Get-RelativeFiles $src
  $destFiles = Get-RelativeFiles $dest
  $report = @()
  foreach ($rel in $srcFiles) {
    if ($destFiles -notcontains $rel) {
      $report += "Only in ${src}: $rel"
    } elseif ((Get-FileHash -LiteralPath (Join-Path $src $rel)).Hash -ne (Get-FileHash -LiteralPath (Join-Path $dest $rel)).Hash) {
      $report += "Files differ: $rel"
    }
  }
  foreach ($rel in $destFiles) {
    if ($srcFiles -notcontains $rel) { $report += "Only in ${dest}: $rel" }
  }
  if ($report.Count -gt 0) {
    [Console]::Error.WriteLine("warning: drift detected for '$name':")
    $report | ForEach-Object { [Console]::Error.WriteLine($_) }
    $driftFound = $true
  }
}

if ($driftFound) {
  [Console]::Error.WriteLine('Sync completed with drift warnings above - inspect before trusting the mirror.')
  exit 2
}

Write-Host 'All synced skills verified identical to the repository source.'
