#
# 构建学习端生产包，并在本机启动单入口静态服务：
# - 非后端路径直接返回 apps/web/dist
# - /api、/question-assets、/guide-assets、/uploads 代理到本机后端
#
# 常见用法：
#   npm run dev:web:public:dist
#
param(
    [string]$ListenHost = "127.0.0.1",
    [int]$Port = 5173,
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$serverScript = Join-Path $repoRoot "scripts\serve-web-build.mjs"
$distEntry = Join-Path $repoRoot "apps\web\dist\index.html"
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue

if (-not $nodeCommand) {
    throw "Node.js executable 'node' was not found in PATH."
}

if (-not (Test-Path -LiteralPath $serverScript)) {
    throw "Static server script was not found: $serverScript"
}

if (-not $SkipBuild) {
    Push-Location $repoRoot
    try {
        & npm --workspace apps/web run build
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}

if (-not (Test-Path -LiteralPath $distEntry)) {
    throw "Build output was not found: $distEntry"
}

$env:PUBLIC_WEB_HOST = $ListenHost
$env:PUBLIC_WEB_PORT = "$Port"
$env:PUBLIC_BACKEND_HOST = "127.0.0.1"
$env:PUBLIC_BACKEND_PORT = "8000"

Write-Host ("[public-web-build] host={0}" -f $ListenHost)
Write-Host ("[public-web-build] port={0}" -f $Port)
Write-Host ("[public-web-build] dist={0}" -f $distEntry)

Push-Location $repoRoot
try {
    & $nodeCommand.Source $serverScript
    exit $LASTEXITCODE
} finally {
    Pop-Location
}

