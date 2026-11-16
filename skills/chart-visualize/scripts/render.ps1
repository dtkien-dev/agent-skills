# Render a Mermaid file to PNG/SVG/PDF with Mermaid CLI.
# Usage: render.ps1 <input.mmd> [output.png|output.svg|output.pdf]
param(
  [Parameter(Mandatory = $true)][string]$In,
  [string]$Out
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $In -PathType Leaf)) { Write-Error "input not found: $In"; exit 2 }
if (-not $Out) { $Out = [IO.Path]::ChangeExtension($In, '.png') }
$ext = [IO.Path]::GetExtension($Out).ToLowerInvariant()
if ($ext -notin '.png', '.svg', '.pdf') { Write-Error 'output must end in .png, .svg, or .pdf'; exit 2 }

if (Get-Command mmdc -ErrorAction SilentlyContinue) { $cmd = @('mmdc') }
elseif (Get-Command npx -ErrorAction SilentlyContinue) { $cmd = @('npx', '-y', '@mermaid-js/mermaid-cli') }
else { Write-Error 'need Node.js (npx) or mmdc on PATH'; exit 3 }

$theme = if ($env:MMDC_THEME) { $env:MMDC_THEME } else { 'default' }
$bg = if ($env:MMDC_BG) { $env:MMDC_BG } else { 'white' }
$cfg = New-TemporaryFile
try {
  Set-Content -LiteralPath $cfg -Value '{"args":["--no-sandbox","--disable-setuid-sandbox"]}' -Encoding ascii
  if (Test-Path -LiteralPath $Out) { Remove-Item -LiteralPath $Out }
  $argv = @('-q', '-i', $In, '-o', $Out, '-t', $theme, '-b', $bg, '-p', $cfg.FullName)
  if ($ext -eq '.png') { $argv += @('-s', '2') }
  $exe = $cmd[0]; $pre = @($cmd | Select-Object -Skip 1)
  $log = (& $exe @pre @argv 2>&1 | Out-String)
  if ($LASTEXITCODE -ne 0) {
    # First run on a machine: Puppeteer's headless browser is not downloaded yet.
    if ($log -match 'Could not find chrome-headless-shell \(ver\. ([0-9.]+)\)') {
      $cache = if ($env:PUPPETEER_CACHE_DIR) { $env:PUPPETEER_CACHE_DIR } else { Join-Path $HOME '.cache/puppeteer' }
      Write-Host "installing chrome-headless-shell@$($Matches[1]) (one-time download)..."
      & npx -y '@puppeteer/browsers' install "chrome-headless-shell@$($Matches[1])" --path $cache
      $log = (& $exe @pre @argv 2>&1 | Out-String)
    }
    if ($LASTEXITCODE -ne 0) {
      $log -split "`r?`n" | Where-Object { $_ -notmatch '^npm notice|^\s*at |intercept\.invalid' } | Write-Host
      exit 1
    }
  }
} finally { Remove-Item -LiteralPath $cfg -ErrorAction SilentlyContinue }

$item = Get-Item -LiteralPath $Out -ErrorAction SilentlyContinue
if (-not $item -or $item.Length -eq 0) { Write-Error "renderer produced no output: $Out"; exit 1 }
Write-Output "OK $Out $($item.Length)"
