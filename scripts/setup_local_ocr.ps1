# Extract a pinned Tesseract distribution into this checkout. No installer runs.
$ErrorActionPreference = 'Stop'
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$toolRoot = [IO.Path]::GetFullPath((Join-Path $repoRoot '.tools'))
if (-not $toolRoot.StartsWith($repoRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Tool directory must stay inside the repository.'
}
$archiveRoot = Join-Path $toolRoot 'archives'
$extractRoot = Join-Path $toolRoot '7zip'
$ocrRoot = Join-Path $toolRoot 'tesseract'
New-Item -ItemType Directory -Path $archiveRoot,$extractRoot,$ocrRoot -Force | Out-Null

function Get-VerifiedDownload($url, $destination, $expectedHash) {
    if (-not (Test-Path -LiteralPath $destination)) {
        Invoke-WebRequest -Uri $url -OutFile $destination
    }
    $actualHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
    if ($actualHash -ne $expectedHash) { throw "Checksum mismatch for $destination; inspect the file before proceeding." }
}

$bootstrap = Join-Path $archiveRoot '7zr.exe'
$extractPackage = Join-Path $archiveRoot '7z2605-x64.exe'
$ocrPackage = Join-Path $archiveRoot 'tesseract-ocr-w64-setup-5.4.0.20240606.exe'
Get-VerifiedDownload 'https://github.com/ip7z/7zip/releases/download/26.05/7zr.exe' $bootstrap '9BF582B894DFA665F852D7E9112B02290A1C303C2D95A21FCDC41FFCB03143B7'
Get-VerifiedDownload 'https://github.com/ip7z/7zip/releases/download/26.05/7z2605-x64.exe' $extractPackage 'FD99E86F57D8F429EF5ED045BF98315AF962E2309B0F1BA87A147A44C71647D0'
Get-VerifiedDownload 'https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe' $ocrPackage 'C885FFF6998E0608BA4BB8AB51436E1C6775C2BAFC2559A19B423E18678B60C9'
& $bootstrap x $extractPackage "-o$extractRoot" -y
if ($LASTEXITCODE -gt 1) { throw 'Could not extract local archive tool.' }
& (Join-Path $extractRoot '7z.exe') x $ocrPackage "-o$ocrRoot" -y
if ($LASTEXITCODE -gt 1) { throw 'Could not extract local Tesseract package.' }
& (Join-Path $ocrRoot 'tesseract.exe') --version
if ($LASTEXITCODE -ne 0) { throw 'Local Tesseract failed its version check.' }
Write-Output "Local OCR ready at $ocrRoot. No registry or system PATH changes were made."
