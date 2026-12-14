# quant-stack installer for Windows (PowerShell 5+).
#
# One line, from any PowerShell window:
#   irm https://raw.githubusercontent.com/ZycaZel/quant-stack/main/install.ps1 | iex
#
# Or from a downloaded copy:
#   powershell -ExecutionPolicy Bypass -File install.ps1            (menu)
#   powershell -ExecutionPolicy Bypass -File install.ps1 install all

function Invoke-QuantStack {
  param([string[]]$StackArgs)
  $ErrorActionPreference = 'Stop'
  $LocalBin = Join-Path $env:USERPROFILE '.local\bin'

  function Have($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
  function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ";$LocalBin"
  }

  Write-Host "`n  quant-stack - setting up git and uv`n" -ForegroundColor Cyan

  # Where stack.py lives: next to this script, or downloaded when run through 'irm | iex'.
  $Here = $null
  if ($PSCommandPath) { $Here = Split-Path -Parent $PSCommandPath }
  if (-not $Here -or -not (Test-Path (Join-Path $Here 'stack.py'))) {
    $Here = Join-Path $env:USERPROFILE 'quant-stack-app'
    Write-Host "  Downloading quant-stack to $Here ..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $zip = Join-Path $env:TEMP 'quant-stack-main.zip'
    $tmp = Join-Path $env:TEMP 'quant-stack-unzip'
    Invoke-WebRequest 'https://github.com/ZycaZel/quant-stack/archive/refs/heads/main.zip' -OutFile $zip -UseBasicParsing
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip -DestinationPath $tmp -Force
    if (Test-Path $Here) { Remove-Item $Here -Recurse -Force }
    Move-Item (Join-Path $tmp 'quant-stack-main') $Here
    Remove-Item $zip, $tmp -Recurse -Force -ErrorAction SilentlyContinue
  }

  if (-not (Have git)) {
    if (Have winget) {
      Write-Host '  Installing Git...'
      winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
      Refresh-Path
    }
    if (-not (Have git)) { Write-Host '  Git is required: https://git-scm.com/download/win  (install it, then run this again)' -ForegroundColor Red; $global:LASTEXITCODE = 1; return }
  }

  if (-not (Have uv)) {
    Write-Host '  Installing uv (Python and package manager)...'
    powershell -ExecutionPolicy Bypass -NoProfile -Command "irm https://astral.sh/uv/install.ps1 | iex"
    Refresh-Path
    if (-not (Have uv)) { Write-Host '  uv did not install. See https://docs.astral.sh/uv/' -ForegroundColor Red; $global:LASTEXITCODE = 1; return }
  }

  if (-not (Have node) -and (Have winget)) {
    $ans = Read-Host '  Node.js is needed for TradingAgents (repo 3). Install Node.js LTS now? [Y/n]'
    if ($ans -notmatch '^(n|no)$') {
      winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-package-agreements --accept-source-agreements
      Refresh-Path
    }
  }

  # A 'quant-stack' command you can use from any new terminal.
  New-Item -ItemType Directory -Force -Path $LocalBin | Out-Null
  $Shim = Join-Path $LocalBin 'quant-stack.cmd'
  Set-Content -Path $Shim -Encoding ASCII -Value "@echo off`r`nset PYTHONIOENCODING=utf-8`r`nuv run --quiet --python 3.12 --no-project `"$Here\stack.py`" %*"
  $ErrorActionPreference = 'Continue'
  uv tool update-shell 2>$null | Out-Null
  git config --global core.longpaths true 2>$null

  # Not captured or piped, so Python writes straight to this console window (menus, colours, any language).
  $env:PYTHONIOENCODING = 'utf-8'
  uv run --quiet --python 3.12 --no-project "$Here\stack.py" @StackArgs
}

Invoke-QuantStack -StackArgs $args
# Only exit when run as a script file: 'exit' inside 'irm | iex' would close your PowerShell window.
if ($PSCommandPath) { exit $LASTEXITCODE }
