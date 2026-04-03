#
# 停止 apps/api 下由仓库脚本启动的 FastAPI 服务。
# 默认只处理监听 127.0.0.1:8000 的当前仓库后端，避免误杀其他进程。
#
# 可选参数：
# -Port 指定目标端口，默认 8000
#
param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir
$apiDir = Join-Path $repoRoot "apps\\api"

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

$listener = Get-ListeningProcessDetails -LocalPort $Port
if (-not $listener) {
    Write-Host ("No listening service was found on port {0}." -f $Port)
    return
}

$commandLine = [string]$listener.CommandLine
$isCurrentRepoBackend = $false
if ($commandLine) {
    $isCurrentRepoBackend = (
        $commandLine.IndexOf($apiDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $commandLine.IndexOf("uvicorn", [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $commandLine.IndexOf("app.main:app", [System.StringComparison]::OrdinalIgnoreCase) -ge 0
    )
}

if (-not $isCurrentRepoBackend) {
    $processName = if ($listener.Name) { $listener.Name } else { "unknown" }
    $executablePath = if ($listener.Executable) { $listener.Executable } else { "unknown" }
    $displayCommandLine = if ($listener.CommandLine) { $listener.CommandLine } else { "unknown" }
    throw @(
        ("Port {0} is occupied by PID {1} ({2}), but it does not look like this repo's backend." -f $Port, $listener.ProcessId, $processName)
        ("Executable: {0}" -f $executablePath)
        ("CommandLine: {0}" -f $displayCommandLine)
        "Refusing to stop it automatically."
    ) -join [Environment]::NewLine
}

Stop-Process -Id $listener.ProcessId -Force
Write-Host ("Stopped backend process on port {0}." -f $Port)
Write-Host ("PID: {0}" -f $listener.ProcessId)
