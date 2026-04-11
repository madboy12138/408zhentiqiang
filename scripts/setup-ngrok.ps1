#
# 配置 ngrok authtoken，写入当前用户的默认配置文件。
#
# 常见用法：
#   npm run dev:ngrok:auth -- -Authtoken <你的token>
#
param(
    [Parameter(Mandatory = $true)]
    [string]$Authtoken
)

$ErrorActionPreference = "Stop"

$ngrokPrimary = Join-Path $env:LOCALAPPDATA "Programs\ngrok\ngrok.exe"
$ngrokCommand = if (Test-Path $ngrokPrimary) {
    $ngrokPrimary
} else {
    $resolved = Get-Command ngrok -ErrorAction SilentlyContinue
    if ($resolved) { $resolved.Source } else { $null }
}

if (-not $ngrokCommand) {
    throw "ngrok was not found. Install it first."
}

$trimmedToken = ([string]$Authtoken).Trim()
if (-not $trimmedToken) {
    throw "Authtoken must not be empty."
}

& $ngrokCommand config add-authtoken $trimmedToken
exit $LASTEXITCODE

