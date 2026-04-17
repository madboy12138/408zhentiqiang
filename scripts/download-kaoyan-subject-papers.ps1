param(
    [Parameter(Mandatory = $true)]
    [int]$SubjectCode,
    [string]$Destination = "",
    [int]$PageSize = 100
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$apiBase = 'https://api.kmf.com/api-cpp/user/official'
$aesKey = [System.Text.Encoding]::UTF8.GetBytes('625202f9149e061d')
$aesIv = [System.Text.Encoding]::UTF8.GetBytes('5efd3f6060e20330')
$repoRoot = Split-Path -Parent $PSScriptRoot
$resolvedDestination = if ([string]::IsNullOrWhiteSpace($Destination)) {
    "assets/kaoyan-paper-$SubjectCode"
}
else {
    $Destination
}
$outputDir = Join-Path $repoRoot $resolvedDestination
$requestHeaders = @{
    'Accept-Encoding' = 'identity'
    'User-Agent' = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/135.0 Safari/537.36'
}

function Get-UrlString {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Url
    )

    return (Invoke-WebRequest -UseBasicParsing -Headers $requestHeaders -Uri $Url).Content
}

function Download-UrlToFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Url,
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    Invoke-WebRequest -UseBasicParsing -Headers $requestHeaders -Uri $Url -OutFile $Path
}

function Decrypt-KaoYanResult {
    param(
        [Parameter(Mandatory = $true)]
        [string]$CipherText
    )

    $aes = [System.Security.Cryptography.Aes]::Create()
    try {
        $aes.Mode = [System.Security.Cryptography.CipherMode]::CBC
        $aes.Padding = [System.Security.Cryptography.PaddingMode]::PKCS7
        $aes.Key = $aesKey
        $aes.IV = $aesIv

        $decryptor = $aes.CreateDecryptor()
        $cipherBytes = [Convert]::FromBase64String($CipherText)
        $memoryStream = New-Object System.IO.MemoryStream(, $cipherBytes)
        try {
            $cryptoStream = New-Object System.Security.Cryptography.CryptoStream(
                $memoryStream,
                $decryptor,
                [System.Security.Cryptography.CryptoStreamMode]::Read
            )
            try {
                $reader = New-Object System.IO.StreamReader($cryptoStream, [System.Text.Encoding]::UTF8)
                try {
                    return $reader.ReadToEnd()
                }
                finally {
                    $reader.Dispose()
                }
            }
            finally {
                $cryptoStream.Dispose()
            }
        }
        finally {
            $memoryStream.Dispose()
        }
    }
    finally {
        $aes.Dispose()
    }
}

function Invoke-KaoYanApi {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $rawContent = Get-UrlString -Url "$apiBase/$Path"
    try {
        $response = $rawContent | ConvertFrom-Json
    }
    catch {
        $previewLength = [Math]::Min(200, $rawContent.Length)
        $preview = $rawContent.Substring(0, $previewLength)
        throw "Non-JSON response for ${Path}: $preview"
    }

    if ($response.status -ne 200) {
        throw "API request failed: $Path"
    }

    $jsonText = Decrypt-KaoYanResult -CipherText $response.result
    return $jsonText | ConvertFrom-Json
}

function Test-PdfFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $header = New-Object byte[] 4
        [void]$stream.Read($header, 0, 4)
        return [System.Text.Encoding]::ASCII.GetString($header) -eq '%PDF'
    }
    finally {
        $stream.Dispose()
    }
}

function Get-SortableCreatedAt {
    param(
        [Parameter(Mandatory = $false)]
        [object]$Value
    )

    if ($null -eq $Value -or [string]::IsNullOrWhiteSpace([string]$Value)) {
        return [datetime]::MinValue
    }

    return [datetime]$Value
}

New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
Get-ChildItem -Path $outputDir -Filter "$SubjectCode-*.pdf" -File -ErrorAction SilentlyContinue | Remove-Item -Force
Remove-Item -Path (Join-Path $outputDir 'manifest.json') -Force -ErrorAction SilentlyContinue

$config = Invoke-KaoYanApi -Path 'material/config'
$subject = $config.subjects | Where-Object { $_.subject_code -eq $SubjectCode }
if (-not $subject) {
    throw "Subject code $SubjectCode was not found in KaoYan config."
}

$materialList = Invoke-KaoYanApi -Path ("material/list?year=&subject_type={0}&subject_id={1}&page=1&limit={2}" -f $subject.subject_type, $subject.id, $PageSize)
$records = @(
    $materialList.data |
        Group-Object year |
        ForEach-Object {
            $_.Group |
                Sort-Object @{
                    Expression = { Get-SortableCreatedAt -Value $_.created_at }
                } -Descending |
                Select-Object -First 1
        } |
        Sort-Object year
)

if ($records.Count -eq 0) {
    throw "No papers were returned for subject code $SubjectCode."
}

$manifest = @()

foreach ($record in $records) {
    $savedName = "$SubjectCode-$($record.year).pdf"
    $savedPath = Join-Path $outputDir $savedName

    Download-UrlToFile -Url $record.file_path -Path $savedPath

    if (-not (Test-PdfFile -Path $savedPath)) {
        throw "Downloaded file is not a valid PDF: $savedName"
    }

    $fileInfo = Get-Item $savedPath
    $hash = (Get-FileHash -Path $savedPath -Algorithm SHA256).Hash

    $manifest += [pscustomobject]@{
        year = $record.year
        saved_file = $savedName
        title = $record.title
        original_file_name = $record.file_name
        source_url = $record.file_path
        size_bytes = $fileInfo.Length
        sha256 = $hash
    }
}

$manifestPath = Join-Path $outputDir 'manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -Path $manifestPath -Encoding UTF8

$summary = [pscustomobject]@{
    subject_code = $SubjectCode
    subject_name = $subject.subject_name
    subject_type = $subject.subject_type_name
    record_count = $manifest.Count
    output_directory = $resolvedDestination
    generated_at = (Get-Date).ToString('s')
    files = $manifest
}

$summary | ConvertTo-Json -Depth 5
