# One-time Windows setup: creates .\venv with Python 3.11+, installs the
# requirements and Playwright's Chromium, and creates .env from
# .env.example if it doesn't exist yet. Safe to re-run.
#
#   powershell -ExecutionPolicy Bypass -File scheduling\setup_windows.ps1
#
# Set JOBMONITOR_PYTHON to a python.exe path to choose the interpreter.

$ErrorActionPreference = "Stop"
Set-Location -Path (Join-Path $PSScriptRoot "..")

function Test-Python {
    # True if the command runs and is Python 3.11 or newer.
    param([string[]]$Cmd)
    try {
        $exe = $Cmd[0]
        $rest = @($Cmd | Select-Object -Skip 1)
        & $exe @rest -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

if (-not (Test-Path ".\venv\Scripts\python.exe")) {
    $candidates = @()
    if ($env:JOBMONITOR_PYTHON) { $candidates += , @($env:JOBMONITOR_PYTHON) }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidates += , @("py", "-3.13")
        $candidates += , @("py", "-3.12")
        $candidates += , @("py", "-3.11")
        $candidates += , @("py", "-3")
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    # The WindowsApps python.exe is only a Microsoft Store shortcut.
    if ($python -and $python.Source -notlike "*\WindowsApps\*") {
        $candidates += , @($python.Source)
    }

    $chosen = $null
    foreach ($c in $candidates) {
        if (Test-Python $c) { $chosen = $c; break }
    }
    if (-not $chosen) {
        throw ("No Python 3.11+ found. Install one with " +
               "'winget install Python.Python.3.12', open a new PowerShell " +
               "window, and run this again.")
    }

    Write-Output "Creating venv with: $($chosen -join ' ')"
    $exe = $chosen[0]
    $rest = @($chosen | Select-Object -Skip 1)
    & $exe @rest -m venv venv
    if ($LASTEXITCODE -ne 0) { throw "Creating the venv failed." }
} else {
    Write-Output "venv already exists, reusing it."
}

$venvPy = ".\venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Upgrading pip failed." }
& $venvPy -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Installing requirements failed." }
& $venvPy -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw "Installing Chromium failed." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Output "Created .env from .env.example (edit it to add GEMINI_API_KEY / JOBMONITOR_GIT_SYNC)."
}

New-Item -ItemType Directory -Force -Path "logs" | Out-Null
Write-Output "Setup done."
