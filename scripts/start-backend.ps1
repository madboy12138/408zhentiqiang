param(
    [int]$Port = 8000,
    [string]$ListenHost = "127.0.0.1",
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir
$apiDir = Join-Path $repoRoot "apps\\api"
$pythonExe = Join-Path $apiDir ".venv\\Scripts\\python.exe"
$logsDir = Join-Path $repoRoot "artifacts\\logs"
$stdoutLog = Join-Path $logsDir ("backend-{0}.out.log" -f $Port)
$stderrLog = Join-Path $logsDir ("backend-{0}.err.log" -f $Port)

if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Backend virtualenv Python was not found: $pythonExe"
}

if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port ${Port} is already in use. Stop the existing service or choose another port."
}

New-Item -ItemType Directory -Path $logsDir -Force | Out-Null

$arguments = @(
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    $ListenHost,
    "--port",
    "$Port"
)

if (-not $NoReload) {
    $arguments += "--reload"
}

$process = Start-Process `
    -FilePath $pythonExe `
    -ArgumentList $arguments `
    -WorkingDirectory $apiDir `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru

Write-Host ("Backend started on http://{0}:{1}" -f $ListenHost, $Port)
Write-Host ("PID: {0}" -f $process.Id)
Write-Host ("stdout: {0}" -f $stdoutLog)
Write-Host ("stderr: {0}" -f $stderrLog)
