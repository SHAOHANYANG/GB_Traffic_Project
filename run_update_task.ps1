param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$pythonPath = $env:DASHBOARD_PYTHON
if (-not $pythonPath) {
    $pythonPath = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
        $pythonPath = 'D:\anaconda\python.exe'
    }
    if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
        $pythonPath = (Get-Command python.exe -ErrorAction Stop).Source
    }
}
$logDirectory = Join-Path $PSScriptRoot 'data\releases'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$logPath = Join-Path $logDirectory 'scheduled_update.log'
$arguments = @((Join-Path $PSScriptRoot 'src\update_release.py'), '--project', $PSScriptRoot)
if ($CheckOnly) { $arguments += '--check-only' }
"`nStarted $(Get-Date -Format o)" | Out-File -LiteralPath $logPath -Append -Encoding utf8
& $pythonPath @arguments 2>&1 | Out-File -LiteralPath $logPath -Append -Encoding utf8
$updateExitCode = $LASTEXITCODE
"Finished $(Get-Date -Format o); exit=$updateExitCode" | Out-File -LiteralPath $logPath -Append -Encoding utf8
exit $updateExitCode
