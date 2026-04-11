#
# 为本机服务启动 ngrok HTTP 隧道。
#
# 常见用法：
#   npm run dev:ngrok:api
#   npm run dev:ngrok:web
#
param(
    [int]$Port,
    [string]$ListenHost = "127.0.0.1",
    [string]$Domain = ""
)

$ErrorActionPreference = "Stop"

if ($Port -le 0) {
    throw "Port must be a positive integer."
}

$ngrokCommand = Get-Command ngrok -ErrorAction SilentlyContinue
if (-not $ngrokCommand) {
    throw "ngrok was not found in PATH. Install it first, then run 'ngrok config add-authtoken <token>'."
}

$targetUrl = "http://{0}:{1}" -f $ListenHost, $Port
$ngrokArgs = @("http", $targetUrl)

if ($Domain) {
    $ngrokArgs += @("--domain", $Domain)
}

Write-Host ("[ngrok] target={0}" -f $targetUrl)
if ($Domain) {
    Write-Host ("[ngrok] requested-domain={0}" -f $Domain)
}

& $ngrokCommand.Source @ngrokArgs
exit $LASTEXITCODE
