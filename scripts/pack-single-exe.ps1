# CS Connect - Single-File Portable/Installer .exe Packer
# Packs dist\windows-x64\ into ONE standalone file: dist\CSConnect-Setup.exe

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $Root "dist\windows-x64"
$PortableDir = Join-Path $Root "client\libs\portable"
$OutExe = Join-Path $Root "dist\CSConnect-Setup.exe"

$env:RUSTUP_HOME = "D:\dev-tools\rustup"
$env:CARGO_HOME = "D:\dev-tools\cargo"
$env:Path = "$env:CARGO_HOME\bin;$env:Path"

if (-not (Test-Path "$DistDir\csconnect.exe")) {
    throw "Missing $DistDir\csconnect.exe. Run .\scripts\build-windows.ps1 first."
}

# 1. Ensure portable Cargo.toml metadata is branded
Write-Host "`n[1/3] Updating CSConnect branding metadata..." -ForegroundColor Cyan
python (Join-Path $Root "scripts\apply-branding.py")
if ($LASTEXITCODE -ne 0) { throw "apply-branding.py failed" }

# 2. Ensure brotli Python package is installed
Write-Host "`n[2/3] Checking Python brotli package..." -ForegroundColor Cyan
python -c "import brotli" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing brotli..."
    python -m pip install brotli
    if ($LASTEXITCODE -ne 0) { throw "Failed to install brotli" }
}

# 3. Pack dist\windows-x64 into a single standalone executable
Write-Host "`n[3/3] Packing dist\windows-x64 into single-file CSConnect-Setup.exe..." -ForegroundColor Cyan
Push-Location $PortableDir
try {
    python .\generate.py -f $DistDir -o . -e "$DistDir\csconnect.exe"
    if ($LASTEXITCODE -ne 0) { throw "generate.py failed" }

    $BuiltExe = Join-Path $Root "client\target\release\rustdesk-portable-packer.exe"
    if (-not (Test-Path $BuiltExe)) {
        $BuiltExe = Join-Path $PortableDir "target\release\rustdesk-portable-packer.exe"
    }
    if (-not (Test-Path $BuiltExe)) {
        throw "Expected packed executable not found at $BuiltExe"
    }

    Copy-Item -Path $BuiltExe -Destination $OutExe -Force
    $sizeMB = [math]::Round((Get-Item $OutExe).Length / 1MB, 2)

    Write-Host "`n============================================================" -ForegroundColor Green
    Write-Host " Single-file CSConnect installer is READY!" -ForegroundColor Green
    Write-Host " Output: $OutExe ($sizeMB MB)" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
} finally {
    Pop-Location
}
