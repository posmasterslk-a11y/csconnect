# CS Connect - Build Professional Windows Setup Wizard (CSConnect-Installer-1.5.4.exe)
# Uses Inno Setup 6 (auto-installed via winget if missing)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $Root "dist\windows-x64"
$IssFile = Join-Path $Root "installer\csconnect.iss"

if (-not (Test-Path "$DistDir\csconnect.exe")) {
    throw "Missing $DistDir\csconnect.exe. Run .\scripts\build-windows.ps1 first."
}

function Find-ISCC {
    $candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    foreach ($p in $candidates) {
        if (Test-Path $p) { return $p }
    }
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

$iscc = Find-ISCC
if (-not $iscc) {
    Write-Host "Inno Setup 6 not found. Installing via winget..." -ForegroundColor Cyan
    winget install --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
    $iscc = Find-ISCC
    if (-not $iscc) {
        throw "Inno Setup 6 installation did not complete or ISCC.exe was not found. Open a new terminal and retry."
    }
}

Write-Host "`nBuilding CS Connect Windows Setup Installer..." -ForegroundColor Cyan
& $iscc $IssFile
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed" }

$outExe = Join-Path $Root "dist\CSConnect-Installer-1.5.4.exe"
if (Test-Path $outExe) {
    $sizeMB = [math]::Round((Get-Item $outExe).Length / 1MB, 2)
    Write-Host "`n============================================================" -ForegroundColor Green
    Write-Host " CS Connect Setup Wizard is READY!" -ForegroundColor Green
    Write-Host " Output: $outExe ($sizeMB MB)" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
}
