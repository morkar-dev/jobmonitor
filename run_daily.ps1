# Daily job-monitor run for Windows, scheduled locally with Task Scheduler
# (see scheduling/install_windows.ps1) instead of GitHub Actions. Same
# steps and settings as run_daily.sh:
#   (optional) pull -> main.py -> jobradar_build.py -> (optional) commit + push
#
# Settings, all optional, read from the environment or .env (both
# `export KEY=value` and `KEY=value` lines work):
#   GEMINI_API_KEY        enables the LLM matcher (keyword-only without it)
#   JOBMONITOR_PYTHON     interpreter to use (default: .\venv\Scripts\python.exe,
#                         else `py -3`, else python on PATH)
#   JOBMONITOR_GIT_SYNC=1 git pull before the run, then commit and push
#                         data\ and reports\ after it. Off by default.

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# Job titles are often Hebrew. Without UTF-8 mode, Python's console/log
# output on Windows uses the legacy code page and crashes on them.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

if (Test-Path ".env") {
    foreach ($line in Get-Content ".env" -Encoding UTF8) {
        if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            $value = $Matches[2].Trim('"').Trim("'")
            [Environment]::SetEnvironmentVariable($Matches[1], $value, "Process")
        }
    }
}

if ($env:JOBMONITOR_PYTHON) {
    $py = @($env:JOBMONITOR_PYTHON)
} elseif (Test-Path ".\venv\Scripts\python.exe") {
    $py = @(".\venv\Scripts\python.exe")
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $py = @("py", "-3")
} else {
    $py = @("python")
}
$pyExe = $py[0]
$pyArgs = @($py | Select-Object -Skip 1)

function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "'$Exe $($Arguments -join ' ')' failed with exit code $LASTEXITCODE"
    }
}

$gitSync = $env:JOBMONITOR_GIT_SYNC -eq "1"

Write-Output "=== job monitor run $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

if ($gitSync) {
    Invoke-Checked "git" @("pull", "--rebase", "--autostash")
}

Invoke-Checked $pyExe ($pyArgs + @("main.py"))
Invoke-Checked $pyExe ($pyArgs + @("jobradar_build.py"))

if ($gitSync) {
    Invoke-Checked "git" @("add", "data", "reports")
    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        Write-Output "No changes to commit."
    } else {
        $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd HH:mm")
        Invoke-Checked "git" @("commit", "-m", "Daily job monitor run $stamp UTC (local)")
        $pushed = $false
        for ($i = 1; $i -le 3 -and -not $pushed; $i++) {
            git push
            if ($LASTEXITCODE -eq 0) {
                $pushed = $true
            } else {
                Write-Output "Push rejected (attempt $i/3), pulling and retrying..."
                git pull --rebase
            }
        }
        if (-not $pushed) {
            throw "Push failed 3 times; the commit stays local and goes up with the next run."
        }
    }
}

Write-Output "=== done $(Get-Date -Format 'HH:mm:ss') ==="
