# Downloads Vazirmatn (SIL OFL 1.1) into assets\fonts if missing.
$ErrorActionPreference = "Stop"
$dir = Join-Path (Split-Path -Parent $PSScriptRoot) "assets\fonts"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
foreach ($n in @("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf")) {
    $p = Join-Path $dir $n
    if (-not (Test-Path $p)) {
        Invoke-WebRequest -UseBasicParsing -Uri "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/$n" -OutFile $p
    }
}
Write-Host "Fonts ready: $dir"
