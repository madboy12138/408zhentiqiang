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

$script:scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$script:repoRoot = Split-Path -Parent $script:scriptDir
$script:apiDir = Join-Path $script:repoRoot "apps\api"

function Get-RepoBackendProcesses {
    param(
        [int]$TargetPort
    )

    $allProcesses = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    if (-not $allProcesses) {
        return @()
    }

    return @(
        $allProcesses | Where-Object {
            $commandLine = [string]$_.CommandLine
            $executablePath = [string]$_.ExecutablePath
            $hasRepoPath = (
                ($commandLine -and $commandLine.IndexOf($script:apiDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) -or
                ($executablePath -and $executablePath.IndexOf($script:apiDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0)
            )

            $hasRepoPath -and
            $commandLine -and
            $commandLine.IndexOf("uvicorn", [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $commandLine.IndexOf("app.main:app", [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $commandLine.IndexOf("--port $TargetPort", [System.StringComparison]::OrdinalIgnoreCase) -ge 0
        } |
            Sort-Object ProcessId -Descending
    )
}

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
        ExecutablePath = $processInfo.ExecutablePath
        Executable   = $processInfo.ExecutablePath
        CommandLine  = $processInfo.CommandLine
    }
}

$listener = Get-ListeningProcessDetails -LocalPort $Port
if (-not $listener) {
    Write-Host ("No listening service was found on port {0}." -f $Port)
    return
}

$listenerCommandLine = [string]$listener.CommandLine
$listenerExecutablePath = [string]$listener.ExecutablePath
if (-not $listenerExecutablePath) {
    $listenerExecutablePath = [string]$listener.Executable
}

$listenerHasRepoPath = (
    ($listenerCommandLine -and $listenerCommandLine.IndexOf($script:apiDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) -or
    ($listenerExecutablePath -and $listenerExecutablePath.IndexOf($script:apiDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0)
)

$isCurrentRepoBackend = (
    $listenerHasRepoPath -and
    $listenerCommandLine -and
    $listenerCommandLine.IndexOf("uvicorn", [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
    $listenerCommandLine.IndexOf("app.main:app", [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -and
    $listenerCommandLine.IndexOf("--port $Port", [System.StringComparison]::OrdinalIgnoreCase) -ge 0
)

$backendProcesses = @()
if ($isCurrentRepoBackend) {
    $backendProcesses = Get-RepoBackendProcesses -TargetPort $Port
}

if (-not $isCurrentRepoBackend -or $backendProcesses.Count -eq 0) {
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

Stop-Process -Id ($backendProcesses | Select-Object -ExpandProperty ProcessId) -Force
Write-Host ("Stopped backend process on port {0}." -f $Port)
Write-Host ("PIDs: {0}" -f (($backendProcesses | Select-Object -ExpandProperty ProcessId) -join ", "))
