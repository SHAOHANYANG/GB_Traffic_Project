param([ValidateRange(0,23)][int]$Hour=9)
$ErrorActionPreference = 'Stop'
$projectPath = $PSScriptRoot
$pythonPath = 'D:\anaconda\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    $pythonPath = (Get-Command python -ErrorAction Stop).Source
}
$scriptPath = Join-Path $projectPath 'src\update_release.py'
$action = New-ScheduledTaskAction -Execute $pythonPath -Argument ('"{0}" --project "{1}"' -f $scriptPath,$projectPath) -WorkingDirectory $projectPath
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At ([datetime]::Today.AddHours($Hour))
$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4) -StartWhenAvailable
Register-ScheduledTask -TaskName 'GB_STATS19_Release_Update' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Check official STATS19 snapshots and publish a validated local dashboard release.' -Force | Out-Null
Get-ScheduledTask -TaskName 'GB_STATS19_Release_Update' | Select-Object TaskName,State
