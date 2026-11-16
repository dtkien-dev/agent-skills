#Requires -Version 5.1
<#
.SYNOPSIS
  sync-kiro-skill.ps1 - Windows PowerShell counterpart of sync-kiro-skill.sh:
  sync the Kiro-native skills under kiro/ in this repository into
  ~/.kiro/crew/skills/kiro-skill/<name>/.

.DESCRIPTION
  Source of truth: <repo>/kiro/<name>/ and the portable <repo>/skills/<name>/
                    (this repository; kiro/ wins when both hold the same name)
  Destination:      ~/.kiro/crew/skills/kiro-skill/<name>/  (override with KIRO_SKILLS_DEST)

  The sync is one-way and source-wins: repository files overwrite their
  destination copies, while destination-only files are left untouched. It
  never touches ~/.kiro/crew/skills/imported/codex/, which is KiroCrew's own
  mirror of imported Codex skills. No rsync is needed.

.EXAMPLE
  .\scripts\sync-kiro-skill.ps1              # sync every skill under kiro/ and skills/
.EXAMPLE
  .\scripts\sync-kiro-skill.ps1 discuss plan # sync only the named skill(s)
#>
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Names)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$srcRoots = @((Join-Path $repoRoot 'kiro'), (Join-Path $repoRoot 'skills'))
$destRoot = if ($env:KIRO_SKILLS_DEST) { $env:KIRO_SKILLS_DEST } else { [IO.Path]::Combine($HOME, '.kiro', 'crew', 'skills', 'kiro-skill') }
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

# Discover every skill: a direct child of kiro/ or skills/ containing a
# SKILL.md. Roots are scanned in order, so a kiro/<name> skill wins over a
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
