# Resume the already declared GPU campaign from its last saved epoch.
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$campaignDir = Join-Path $project 'runs/campaign-256-v2'
$python = Join-Path $project '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw "Missing project Python: $python" }
if (-not (Test-Path -LiteralPath (Join-Path $campaignDir 'declaration.json'))) { throw 'Campaign declaration is missing' }
$pidFile = Join-Path $campaignDir 'process-id.txt'
if (Test-Path -LiteralPath $pidFile) {
    $oldPid = [int](Get-Content -LiteralPath $pidFile -Raw)
    $oldProcess = Get-Process -Id $oldPid -ErrorAction SilentlyContinue
    if ($oldProcess -and $oldProcess.Path -eq $python) { throw "Campaign Python is already running (PID $oldPid)" }
}
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdoutPath = Join-Path $campaignDir "training-resume-$stamp.stdout.log"
$stderrPath = Join-Path $campaignDir "training-resume-$stamp.stderr.log"
$process = Start-Process -FilePath $python -ArgumentList @('-u', '-m', 'tools.run_full_v2') -WorkingDirectory $project -WindowStyle Hidden -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -PassThru
Set-Content -LiteralPath $pidFile -Value $process.Id
Add-Content -LiteralPath (Join-Path $campaignDir 'launch-history.txt') -Value "$stamp PID=$($process.Id) stdout=$stdoutPath stderr=$stderrPath"
Write-Output "Resumed campaign as PID $($process.Id); logs: $stdoutPath"
