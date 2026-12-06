# Builds dist\FloraGuard.exe (single file, no console, asks for admin).
param([switch]$SkipInstall)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not $SkipInstall) {
    python -m pip install -r requirements.txt pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
}
& "$PSScriptRoot\get-fonts.ps1"

python -m PyInstaller --noconfirm --clean --onefile --noconsole --uac-admin `
    --name FloraGuard --icon assets\icon.ico `
    --add-data "assets;assets" --add-data "branding.json;." `
    --collect-all customtkinter --hidden-import pystray._win32 `
    floraguard.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$h = (Get-FileHash dist\FloraGuard.exe -Algorithm SHA256).Hash.ToLower()
"$h  FloraGuard.exe" | Out-File -Encoding ascii dist\FloraGuard.exe.sha256
Write-Host "Done: dist\FloraGuard.exe  (sha256: $h)"
