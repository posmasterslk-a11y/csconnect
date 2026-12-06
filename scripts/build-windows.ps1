# CS Connect - Local Windows x64 Release Build Script
# Prerequisites: Run .\scripts\setup-windows-toolchain.ps1 first.

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ClientDir = Join-Path $Root "client"
$OutDir = Join-Path $Root "dist\windows-x64"

$env:RUSTUP_HOME = "D:\dev-tools\rustup"
$env:CARGO_HOME = "D:\dev-tools\cargo"
$env:VCPKG_ROOT = "D:\dev-tools\vcpkg"
$env:VCPKG_DOWNLOADS = "D:\dev-tools\vcpkg-downloads"
$env:VCPKG_DEFAULT_BINARY_CACHE = "D:\dev-tools\vcpkg-cache"
$env:VCPKG_DEFAULT_HOST_TRIPLET = "x64-windows-static"
$env:LIBCLANG_PATH = "C:\Program Files\LLVM\bin"
$env:Path = "$env:CARGO_HOME\bin;$env:Path"

# Ensure Visual Studio Build Tools & LLVM exist
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) {
    throw "Visual Studio Build Tools not found. Run .\scripts\setup-windows-toolchain.ps1 first."
}
if (-not (Test-Path "$env:LIBCLANG_PATH\libclang.dll")) {
    throw "LLVM (libclang.dll) not found at $env:LIBCLANG_PATH. Run .\scripts\setup-windows-toolchain.ps1 first."
}

# 1. Re-apply CS Connect branding & server config
Write-Host "`n[1/6] Applying CS Connect branding..." -ForegroundColor Cyan
python (Join-Path $Root "scripts\apply-branding.py")
if ($LASTEXITCODE -ne 0) { throw "Branding script failed" }

Push-Location $ClientDir
try {
    # 2. Apply Flutter 3.44 compatibility patches (idempotent)
    Write-Host "`n[2/6] Applying Flutter 3.44 source patches..." -ForegroundColor Cyan
    $gitBash = "C:\Program Files\Git\bin\bash.exe"
    if (Test-Path $gitBash) {
        & $gitBash ".github/patches/apply_flutter_3.44_source_patches.sh"
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Flutter 3.44 patch script returned $LASTEXITCODE (may already be applied)."
        }
    } else {
        Write-Warning "Git Bash not found at $gitBash; skipping Flutter 3.44 source patch script."
    }

    # 3. Get Flutter packages
    Write-Host "`n[3/6] Fetching Flutter dependencies..." -ForegroundColor Cyan
    Push-Location (Join-Path $ClientDir "flutter")
    try {
        flutter pub get
        if ($LASTEXITCODE -ne 0) { throw "flutter pub get failed" }
    } finally {
        Pop-Location
    }

    # 4. Generate Flutter-Rust bridge files (only if not yet generated)
    Write-Host "`n[4/6] Checking Flutter-Rust bridge files..." -ForegroundColor Cyan
    if (-not (Test-Path "src\bridge_generated.rs") -or -not (Test-Path "flutter\lib\generated_bridge.dart")) {
        if (-not (Test-Path "$env:CARGO_HOME\bin\cargo-expand.exe")) {
            Write-Host "Installing cargo-expand 1.0.95..."
            cargo install cargo-expand --version 1.0.95 --locked
            if ($LASTEXITCODE -ne 0) { throw "cargo-expand install failed" }
        }
        if (-not (Test-Path "$env:CARGO_HOME\bin\flutter_rust_bridge_codegen.exe")) {
            Write-Host "Installing flutter_rust_bridge_codegen 1.80.1..."
            cargo install flutter_rust_bridge_codegen --version 1.80.1 --features "uuid" --locked
            if ($LASTEXITCODE -ne 0) { throw "flutter_rust_bridge_codegen install failed" }
        }
        Write-Host "Generating Flutter-Rust bridge bindings..."
        & "$env:CARGO_HOME\bin\flutter_rust_bridge_codegen.exe" `
            --rust-input .\src\flutter_ffi.rs `
            --dart-output .\flutter\lib\generated_bridge.dart `
            --c-output .\flutter\macos\Runner\bridge_generated.h
        if ($LASTEXITCODE -ne 0) { throw "flutter_rust_bridge_codegen failed" }
        Copy-Item -Path ".\flutter\macos\Runner\bridge_generated.h" -Destination ".\flutter\ios\Runner\bridge_generated.h" -Force
    } else {
        Write-Host "Bridge files already exist, skipping codegen." -ForegroundColor Green
    }

    # 5. Install vcpkg static native dependencies (aom, libvpx, opus, libyuv, ffmpeg, etc.)
    Write-Host "`n[5/6] Installing vcpkg dependencies (first run takes 30-60 mins, cached afterward)..." -ForegroundColor Cyan
    & "$env:VCPKG_ROOT\vcpkg.exe" install --triplet x64-windows-static --x-install-root="$env:VCPKG_ROOT\installed"
    if ($LASTEXITCODE -ne 0) { throw "vcpkg install failed" }

    # 6. Build CS Connect Windows portable release
    Write-Host "`n[6/6] Building CS Connect Windows x64 Release..." -ForegroundColor Cyan
    python .\build.py --portable --flutter --skip-portable-pack --hwcodec --vram
    if ($LASTEXITCODE -ne 0) { throw "CS Connect build failed" }

    $ReleaseDir = Join-Path $ClientDir "flutter\build\windows\x64\runner\Release"
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    Copy-Item -Path "$ReleaseDir\*" -Destination $OutDir -Recurse -Force

    Write-Host "`n============================================================" -ForegroundColor Green
    Write-Host " CS Connect Windows build ready!" -ForegroundColor Green
    Write-Host " Output: $OutDir\csconnect.exe" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
} finally {
    Pop-Location
}
