param(
    [string]$ProjectRoot = 'C:\Users\MohammedShamir\Desktop\ChannelAI\ViralUrdu-AI-5v2-VSCode-FIXED-6',
    [string]$CondaEnv = 'viralurdu-clone',
    [string]$CondaExe = 'conda',
    [string]$PythonExe = 'C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe'
)
$ErrorActionPreference = 'Stop'
Set-Location $ProjectRoot

$logDir = Join-Path $ProjectRoot 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$log = Join-Path $logDir "scheduler_$stamp.log"

"[$(Get-Date -Format o)] Starting Tiny Feet$ scheduled pipeline" | Out-File -FilePath $log -Encoding utf8
try {
    if (Test-Path $PythonExe) {
        & $PythonExe -m viralurdu.tinyfeets_pipeline run *>> $log
    } else {
        & $CondaExe run --no-capture-output -n $CondaEnv python -m viralurdu.tinyfeets_pipeline run *>> $log
    }
    $code = $LASTEXITCODE
    "[$(Get-Date -Format o)] Exit code: $code" | Out-File -FilePath $log -Append -Encoding utf8
    exit $code
} catch {
    "[$(Get-Date -Format o)] ERROR: $_" | Out-File -FilePath $log -Append -Encoding utf8
    exit 1
}
