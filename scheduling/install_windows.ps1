# Registers (or re-registers) the daily Task Scheduler task that runs
# run_daily.ps1 as the current user.
#
#   powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1
#   powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1 -Time 07:30
#   powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1 -Uninstall
#
# The time is the PC's local time. If the PC is off or asleep at that time,
# the task runs as soon as possible afterwards (StartWhenAvailable). It runs
# only while you're logged in, so it can use your git credentials. Output
# goes to logs\run_daily.log in the repo.
param(
    [string]$Time = "09:00",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$TaskName = "JobMonitorDaily"
$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Removed task $TaskName."
    return
}

New-Item -ItemType Directory -Force -Path (Join-Path $Repo "logs") | Out-Null

$script = Join-Path $Repo "run_daily.ps1"
$log = Join-Path $Repo "logs\run_daily.log"
# Run through cmd so stdout and stderr are both appended to the log.
$command = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$script`" >> `"$log`" 2>&1"

$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c $command" -WorkingDirectory $Repo
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force | Out-Null

Write-Output "Installed task ${TaskName}: daily at $Time, running $script"
Write-Output "Run it now to test:  Start-ScheduledTask -TaskName $TaskName"
Write-Output "Then check:          Get-Content `"$log`" -Wait"
