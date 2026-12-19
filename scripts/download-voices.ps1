# Install the exact Piper voices used by DiaGuide, including their audio settings.
param([string]$Destination = (Join-Path $PSScriptRoot '..\voices'))
$ErrorActionPreference = 'Stop'
$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'voices.json') -Raw | ConvertFrom-Json
New-Item -Path $Destination -ItemType Directory -Force | Out-Null
foreach ($voice in $manifest.PSObject.Properties) {
    $file = Join-Path $Destination $voice.Name
    $url, $expected = $voice.Value
    if ((Test-Path -LiteralPath $file -PathType Leaf) -and
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $expected) {
        Write-Host "Verified $($voice.Name)"
        continue
    }
    $temp = "$file.$([guid]::NewGuid().ToString('N')).part"
    try {
        Write-Host "Downloading $($voice.Name) from Hugging Face..."
        curl.exe --proto '=https' --proto-redir '=https' --fail --location --silent --show-error --retry 3 --connect-timeout 20 --max-time 900 --output $temp $url
        if ($LASTEXITCODE) { throw "Download failed for $($voice.Name). Check the connection and restart DiaGuide." }
        if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash -ne $expected) {
            throw "Checksum mismatch for $($voice.Name). The downloaded file was rejected."
        }
        Move-Item -LiteralPath $temp -Destination $file -Force
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
    }
}
