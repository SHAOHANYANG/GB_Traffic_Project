param([ValidateRange(0,23)][int]$Hour=9)
$ErrorActionPreference = 'Stop'
$projectPath = $PSScriptRoot
$scriptPath = Join-Path $projectPath 'run_update_task.ps1'
$powershellPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$action = New-ScheduledTaskAction -Execute $powershellPath -Argument ('-NoProfile -WindowStyle Hidden -File "{0}"' -f $scriptPath) -WorkingDirectory $projectPath
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At ([datetime]::Today.AddHours($Hour))
$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4) -StartWhenAvailable
Register-ScheduledTask -TaskName 'GB_STATS19_Release_Update' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Check official STATS19 snapshots and publish a validated local dashboard release.' -Force | Out-Null
Get-ScheduledTask -TaskName 'GB_STATS19_Release_Update' | Select-Object TaskName,State
