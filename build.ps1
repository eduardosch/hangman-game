# Builds the Windows app and installer.
# Requirements: Python, `pip install -r requirements.txt pyinstaller`, and Inno Setup
# (`winget install JRSoftware.InnoSetup`).
# Usage: .\build.ps1 [-Version 1.2.3]
param([string]$Version = "0.0.0")

# Native tools log to stderr, so failures are detected via $LASTEXITCODE below.
Set-Location $PSScriptRoot

Write-Host "==> Building app with PyInstaller"
python -m PyInstaller --noconfirm --clean --onedir --console --name hangman --icon assets\icon.ico `
    --add-data "words:words" --add-data "sounds:sounds" --add-data "assets/icon.png:assets" --add-data "assets/character:assets/character" hangman.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host "==> Locating Inno Setup compiler"
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $candidates = @(
        "$env:ProgramFiles\Inno Setup*\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup*\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup*\ISCC.exe"
    )
    $iscc = Get-ChildItem $candidates -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $iscc) { throw "Inno Setup not found. Install it with: winget install JRSoftware.InnoSetup" }

Write-Host "==> Building installer with $iscc"
& $iscc "/DAppVersion=$Version" "packaging\windows\hangman.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }

Write-Host "==> Done: dist\Hangman-$Version-Windows-Setup.exe"
