param(
    [string]$ProjectRoot = 'C:\Users\MohammedShamir\Desktop\ChannelAI\ViralUrdu-AI-5v2-VSCode-FIXED-6',
    [string]$CondaEnv = 'viralurdu-clone',
    [string]$CondaExe = 'conda',
    [string]$RunTime = '17:00',
    [string]$TaskName = 'Tiny Feet$ - Daily Short'
)
$ErrorActionPreference = 'Stop'

# Ensure script uses absolute project path and Windows Conda env python
$ProjectRoot = (Resolve-Path $ProjectRoot).Path
$runner = Join-Path $ProjectRoot 'scripts\run_scheduled.ps1'
$pythonExe = "C:\Users\MohammedShamir\anaconda3\envs\$CondaEnv\python.exe"
$arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$runner`" -ProjectRoot `"$ProjectRoot`" -CondaEnv `"$CondaEnv`" -CondaExe `"$CondaExe`" -PythonExe `"$pythonExe`""

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments -WorkingDirectory $ProjectRoot
$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
# MultipleInstances IgnoreNew prevents overlapping jobs.
# StartWhenAvailable is intentionally omitted so a missed day never triggers a stale run.
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$trigger = New-ScheduledTaskTrigger -Daily -At ([datetime]::ParseExact($RunTime, 'HH:mm', $null))

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings `
    -Description 'Tiny Feet$ (@tinyfeets786) daily automated YouTube Shorts pipeline. Runs at local Europe/Berlin time so videos schedule cleanly for 18:00.' -Force | Out-Null

Write-Output "Installed: $TaskName at $RunTime (system timezone should be W. Europe Standard Time / Europe/Berlin)"
Write-Output "Logs: $(Join-Path $ProjectRoot 'logs')"
Write-Output "NOTE: The computer must be awake and connected to the internet when the task runs."
Write-Output "NOTE: Unattended public publishing remains DISABLED until you explicitly run: python -m viralurdu.tinyfeets_pipeline enable"
