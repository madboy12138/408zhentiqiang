#
# 以“临时外网访问”模式启动后端：
# - 仍默认监听本机 127.0.0.1，交给 ngrok 等隧道工具转发
# - 允许额外传入一个或多个前端公网 Origin，补进 CORS 白名单
#
# 常见用法：
#   npm run dev:api:public -- -FrontendOrigin https://web-xxxx.ngrok-free.app
#
param(
    [int]$Port = 8000,
    [string]$ListenHost = "127.0.0.1",
    [string[]]$FrontendOrigin = @(),
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"

$defaultOrigins = @(
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174"
)

$normalizedOrigins = @(
    @($defaultOrigins + $FrontendOrigin) |
        Where-Object { $_ } |
        ForEach-Object { ([string]$_).Trim().TrimEnd("/") } |
        Where-Object { $_ } |
        Select-Object -Unique
)

if ($normalizedOrigins.Count -eq 0) {
    throw "At least one allowed origin is required."
}

$env:CORS_ORIGINS = $normalizedOrigins -join ","

Write-Host ("[public-backend] CORS_ORIGINS={0}" -f $env:CORS_ORIGINS)
Write-Host ("[public-backend] listen=http://{0}:{1}" -f $ListenHost, $Port)

$startBackendScript = Join-Path $PSScriptRoot "start-backend.ps1"
$startArgs = @{
    Port = $Port
    ListenHost = $ListenHost
}

if ($NoReload) {
    $startArgs.NoReload = $true
}

& $startBackendScript @startArgs

