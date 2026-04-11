#
# 以“临时外网访问”模式直接启动 Vite，不走仓库默认固定 localhost 包装器。
# 主要用于：
# - 前端通过公网后端地址访问 API
# - 再由 ngrok 等隧道工具把本机前端服务暴露出去
#
# 常见用法：
#   npm run dev:web:public -- -ApiBaseUrl https://api-xxxx.ngrok-free.app
#
param(
    [Parameter(Mandatory = $true)]
    [string]$Workspace,

    [Parameter(Mandatory = $true)]
    [string]$ApiBaseUrl,

    [string]$ListenHost = "127.0.0.1",
    [int]$Port = 0,
    [switch]$StrictPort
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$workspaceDir = Join-Path $repoRoot $Workspace
$viteBin = Join-Path $repoRoot "node_modules\vite\bin\vite.js"
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue

if (-not (Test-Path -LiteralPath $workspaceDir)) {
    throw "Workspace was not found: $workspaceDir"
}

if (-not (Test-Path -LiteralPath $viteBin)) {
    throw "Vite CLI was not found: $viteBin. Run npm install first."
}

if (-not $nodeCommand) {
    throw "Node.js executable 'node' was not found in PATH."
}

$resolvedApiBaseUrl = ([string]$ApiBaseUrl).Trim().TrimEnd("/")
if (-not $resolvedApiBaseUrl) {
    throw "ApiBaseUrl must not be empty."
}

if ($resolvedApiBaseUrl -notmatch "^https?://") {
    throw "ApiBaseUrl must start with http:// or https:// ."
}

$env:VITE_API_BASE_URL = $resolvedApiBaseUrl

$viteArgs = @(
    $viteBin,
    "--host",
    $ListenHost
)

if ($Port -gt 0) {
    $viteArgs += @("--port", "$Port")
}

if ($StrictPort) {
    $viteArgs += "--strictPort"
}

Write-Host ("[public-vite] workspace={0}" -f $Workspace)
Write-Host ("[public-vite] host={0}" -f $ListenHost)
if ($Port -gt 0) {
    Write-Host ("[public-vite] port={0}" -f $Port)
}
Write-Host ("[public-vite] VITE_API_BASE_URL={0}" -f $env:VITE_API_BASE_URL)

Push-Location $workspaceDir
try {
    & $nodeCommand.Source @viteArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
