#
# 后台启动 apps/api 下的 FastAPI 服务。
# 默认监听 127.0.0.1:8000，并把标准输出/错误输出写入 artifacts/logs/。
#
# 可选参数：
# -Port       指定启动端口，默认 8000
# -ListenHost 指定监听地址，默认 127.0.0.1
# -NoReload   禁用 uvicorn 的开发热重载
#
# 脚本会先检查：
# 1. apps/api/.venv/Scripts/python.exe 是否存在
# 2. 目标端口是否已被占用
#    - 给出 PID、可执行文件和命令行，方便快速定位
#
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

function Get-ListeningProcessDetails {
    param(
        [int]$LocalPort
    )

    $connection = Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $connection) {
        return $null
    }

    $processInfo = Get-CimInstance Win32_Process -Filter ("ProcessId = {0}" -f $connection.OwningProcess) -ErrorAction SilentlyContinue
    [PSCustomObject]@{
        ProcessId    = $connection.OwningProcess
        LocalAddress = $connection.LocalAddress
        LocalPort    = $connection.LocalPort
        Name         = $processInfo.Name
        Executable   = $processInfo.ExecutablePath
        CommandLine  = $processInfo.CommandLine
    }
}

if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Backend virtualenv Python was not found: $pythonExe"
}

$existingListener = Get-ListeningProcessDetails -LocalPort $Port
if ($existingListener) {
    $processName = if ($existingListener.Name) { $existingListener.Name } else { "unknown" }
    $executablePath = if ($existingListener.Executable) { $existingListener.Executable } else { "unknown" }
    $commandLine = if ($existingListener.CommandLine) { $existingListener.CommandLine } else { "unknown" }
    $message = @(
        ("Port {0} is already in use by PID {1} ({2})." -f $Port, $existingListener.ProcessId, $processName)
        ("Executable: {0}" -f $executablePath)
        ("CommandLine: {0}" -f $commandLine)
        "If this is the repo backend, run npm run dev:api:stop and try again."
        "Otherwise, stop the existing service or choose another port."
    ) -join [Environment]::NewLine
    throw $message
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
