#
# 后台启动 apps/api 下的 FastAPI 服务。
# 默认监听 127.0.0.1:8000，并把标准输出/错误输出写入 artifacts/logs/。
# 启动后会等待 /api/v1/health 返回成功，再视为就绪。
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
$apiDir = Join-Path $repoRoot "apps\api"
$logsDir = Join-Path $repoRoot "artifacts\logs"
$stdoutLog = Join-Path $logsDir ("backend-{0}.out.log" -f $Port)
$stderrLog = Join-Path $logsDir ("backend-{0}.err.log" -f $Port)
$healthUrl = "http://{0}:{1}/api/v1/health" -f $ListenHost, $Port

function Resolve-FullPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$PathValue
    )

    if ([System.IO.Path]::IsPathRooted($PathValue)) {
        return [System.IO.Path]::GetFullPath($PathValue)
    }

    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location) $PathValue))
}

function Get-BackendPythonCandidates {
    param(
        [Parameter(Mandatory = $true)]
        [string]$WorkspaceDir
    )

    return @(
        (Join-Path $WorkspaceDir ".venv\Scripts\python.exe"),
        (Join-Path $WorkspaceDir ".venv\bin\python")
    )
}

function Format-MissingPythonMessage {
    param(
        [Parameter(Mandatory = $true)]
        [string]$WorkspaceDir,
        [string]$OverridePath = ""
    )

    $lines = @()
    if ($OverridePath) {
        $lines += "API_PYTHON points to a missing file: $OverridePath"
    } else {
        $lines += "Backend virtualenv Python was not found."
    }

    $lines += "Checked paths:"
    foreach ($candidate in (Get-BackendPythonCandidates -WorkspaceDir $WorkspaceDir)) {
        $lines += "- $candidate"
    }
    $lines += "Set API_PYTHON to override the interpreter path for CI or custom environments."

    return $lines -join [Environment]::NewLine
}

function Resolve-BackendPython {
    param(
        [Parameter(Mandatory = $true)]
        [string]$WorkspaceDir
    )

    $overridePath = ([string]$env:API_PYTHON).Trim()
    if ($overridePath) {
        $resolvedOverride = Resolve-FullPath -PathValue $overridePath
        if (Test-Path -LiteralPath $resolvedOverride -PathType Leaf) {
            return $resolvedOverride
        }

        throw (Format-MissingPythonMessage -WorkspaceDir $WorkspaceDir -OverridePath $resolvedOverride)
    }

    foreach ($candidate in (Get-BackendPythonCandidates -WorkspaceDir $WorkspaceDir)) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }

    throw (Format-MissingPythonMessage -WorkspaceDir $WorkspaceDir)
}

$pythonExe = Resolve-BackendPython -WorkspaceDir $apiDir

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

function Wait-BackendHealth {
    param(
        [string]$Url,
        [System.Diagnostics.Process]$Process,
        [int]$TimeoutMilliseconds = 20000
    )

    $existingNoProxy = [string]$env:NO_PROXY
    $existingLowerNoProxy = [string]$env:no_proxy

    try {
        $mergedNoProxy = @($existingNoProxy, "127.0.0.1", "localhost") |
            Where-Object { $_ } |
            ForEach-Object { $_.Split(",") } |
            ForEach-Object { $_.Trim() } |
            Where-Object { $_ } |
            Select-Object -Unique

        if ($mergedNoProxy.Count -gt 0) {
            $env:NO_PROXY = $mergedNoProxy -join ","
            $env:no_proxy = $env:NO_PROXY
        }

        $deadline = (Get-Date).AddMilliseconds($TimeoutMilliseconds)
        while ((Get-Date) -lt $deadline) {
            $Process.Refresh()
            if ($Process.HasExited) {
                return $false
            }

            try {
                $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2 -ErrorAction Stop
                if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300) {
                    return $true
                }
            } catch {
            }

            Start-Sleep -Milliseconds 500
        }

        return $false
    } finally {
        if ($existingNoProxy) {
            $env:NO_PROXY = $existingNoProxy
        } else {
            Remove-Item Env:NO_PROXY -ErrorAction SilentlyContinue
        }

        if ($existingLowerNoProxy) {
            $env:no_proxy = $existingLowerNoProxy
        } else {
            Remove-Item Env:no_proxy -ErrorAction SilentlyContinue
        }
    }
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

if (-not (Wait-BackendHealth -Url $healthUrl -Process $process)) {
    try {
        $process.Refresh()
        if (-not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
    } catch {
    }

    throw @(
        ("Backend failed to become healthy on {0}." -f $healthUrl)
        ("stdout: {0}" -f $stdoutLog)
        ("stderr: {0}" -f $stderrLog)
    ) -join [Environment]::NewLine
}

Write-Host ("Backend started on http://{0}:{1}" -f $ListenHost, $Port)
Write-Host ("PID: {0}" -f $process.Id)
Write-Host ("health: {0}" -f $healthUrl)
Write-Host ("stdout: {0}" -f $stdoutLog)
Write-Host ("stderr: {0}" -f $stderrLog)
