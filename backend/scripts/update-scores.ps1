$ErrorActionPreference = "Stop"

$BackendPath = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $BackendPath ".venv\Scripts\python.exe"
$LogDirectory = Join-Path $BackendPath "logs"
$LogFile = Join-Path $LogDirectory "update-scores.log"

New-Item -ItemType Directory -Force -Path $LogDirectory | Out-Null
Set-Location $BackendPath

"[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Starting scores update" |
    Tee-Object -FilePath $LogFile -Append

& $PythonPath -m Data_Pipeline.updater --mode scores *>&1 |
    Tee-Object -FilePath $LogFile -Append

$ExitCode = $LASTEXITCODE

"[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Finished with exit code $ExitCode" |
    Tee-Object -FilePath $LogFile -Append

exit $ExitCode
