# CS Connect - Windows Local Build Toolchain Setup
# Installs Rust 1.75, vcpkg, LLVM 15.0.6, and Visual Studio 2022 C++ Build Tools onto D:\dev-tools
# Run in an Administrator PowerShell for Visual Studio Build Tools & LLVM installation.

$ErrorActionPreference = "Stop"

# Auto-elevate to Administrator if not already running elevated
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "Requesting Administrator privileges (click 'Yes' on the Windows UAC prompt)..." -ForegroundColor Yellow
    Start-Process powershell.exe -Verb RunAs -ArgumentList @(
        "-NoExit",
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`""
    )
    exit 0
}

$ToolsRoot = "D:\dev-tools"
$RustupHome = "$ToolsRoot\rustup"
$CargoHome = "$ToolsRoot\cargo"
$VcpkgRoot = "$ToolsRoot\vcpkg"
$VcpkgDownloads = "$ToolsRoot\vcpkg-downloads"
$VcpkgCache = "$ToolsRoot\vcpkg-cache"
$VsInstallPath = "$ToolsRoot\VSBuildTools"
$VsCachePath = "$ToolsRoot\VSCache"
$VsSharedPath = "$ToolsRoot\VSShared"
$VcpkgCommit = "9e593bb18ea69cc5095e012465dcd675a822ed0d"

New-Item -ItemType Directory -Force -Path $ToolsRoot, $RustupHome, $CargoHome, $VcpkgDownloads, $VcpkgCache, $VsCachePath, $VsSharedPath | Out-Null

# Persist user environment variables so future terminals & builds use D:\dev-tools
[Environment]::SetEnvironmentVariable("RUSTUP_HOME", $RustupHome, "User")
[Environment]::SetEnvironmentVariable("CARGO_HOME", $CargoHome, "User")
[Environment]::SetEnvironmentVariable("VCPKG_ROOT", $VcpkgRoot, "User")
[Environment]::SetEnvironmentVariable("VCPKG_DOWNLOADS", $VcpkgDownloads, "User")
[Environment]::SetEnvironmentVariable("VCPKG_DEFAULT_BINARY_CACHE", $VcpkgCache, "User")

$env:RUSTUP_HOME = $RustupHome
$env:CARGO_HOME = $CargoHome
$env:VCPKG_ROOT = $VcpkgRoot
$env:VCPKG_DOWNLOADS = $VcpkgDownloads
$env:VCPKG_DEFAULT_BINARY_CACHE = $VcpkgCache

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$CargoHome\bin*") {
    [Environment]::SetEnvironmentVariable("Path", "$CargoHome\bin;$userPath", "User")
}
$env:Path = "$CargoHome\bin;$env:Path"

# 1. Install Rust 1.75 (x86_64-pc-windows-msvc)
Write-Host "`n[1/4] Checking Rust 1.75 toolchain..." -ForegroundColor Cyan
if (-not (Test-Path "$CargoHome\bin\rustup.exe")) {
    $rustupInit = "$ToolsRoot\rustup-init.exe"
    Write-Host "Downloading rustup-init.exe..."
    Invoke-WebRequest -Uri "https://win.rustup.rs/x86_64" -OutFile $rustupInit
    & $rustupInit -y --default-toolchain 1.75-x86_64-pc-windows-msvc --profile default --no-modify-path
    if ($LASTEXITCODE -ne 0) { throw "rustup-init failed" }
} else {
    & "$CargoHome\bin\rustup.exe" toolchain install 1.75-x86_64-pc-windows-msvc
    & "$CargoHome\bin\rustup.exe" default 1.75-x86_64-pc-windows-msvc
}
& "$CargoHome\bin\rustc.exe" --version

# 2. Clone & bootstrap vcpkg at pinned RustDesk 1.5.4 commit
Write-Host "`n[2/4] Setting up vcpkg at $VcpkgRoot..." -ForegroundColor Cyan
if (-not (Test-Path "$VcpkgRoot\.git")) {
    git -c http.sslBackend=openssl clone https://github.com/microsoft/vcpkg.git $VcpkgRoot
}
git -C $VcpkgRoot -c http.sslBackend=openssl fetch origin $VcpkgCommit
git -C $VcpkgRoot checkout $VcpkgCommit
if (-not (Test-Path "$VcpkgRoot\vcpkg.exe")) {
    & "$VcpkgRoot\bootstrap-vcpkg.bat" -disableMetrics
    if ($LASTEXITCODE -ne 0) { throw "vcpkg bootstrap failed" }
}

# 3. Install Visual Studio 2022 Build Tools (Desktop C++ + Windows SDK + CMake + English pack)
Write-Host "`n[3/4] Checking Visual Studio 2022 C++ Build Tools..." -ForegroundColor Cyan
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$hasVs = $false
if (Test-Path $vswhere) {
    $found = & $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($found) {
        Write-Host "Visual Studio C++ Build Tools already installed at: $found" -ForegroundColor Green
        $hasVs = $true
    }
}
if (-not $hasVs) {
    $isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "Visual Studio Build Tools requires Administrator privileges! Please right-click PowerShell -> 'Run as Administrator' and re-run this script."
    }
    $vsInstaller = "$ToolsRoot\vs_BuildTools.exe"
    if (-not (Test-Path $vsInstaller)) {
        Write-Host "Downloading Visual Studio 2022 Build Tools installer..."
        Invoke-WebRequest -Uri "https://aka.ms/vs/17/release/vs_BuildTools.exe" -OutFile $vsInstaller
    }
    Write-Host "Installing Visual Studio 2022 C++ Build Tools to $VsInstallPath (this takes 5-15 minutes)..."
    $proc = Start-Process -FilePath $vsInstaller -Wait -PassThru -ArgumentList @(
        "--passive", "--wait", "--norestart",
        "--installPath", $VsInstallPath,
        "--path", "cache=$VsCachePath",
        "--path", "shared=$VsSharedPath",
        "--addProductLang", "En-us",
        "--add", "Microsoft.VisualStudio.Workload.VCTools",
        "--add", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
        "--add", "Microsoft.VisualStudio.Component.Windows11SDK.22621",
        "--add", "Microsoft.VisualStudio.Component.VC.CMake.Project",
        "--includeRecommended"
    )
    if ($proc.ExitCode -ne 0 -and $proc.ExitCode -ne 3010) {
        throw "Visual Studio Build Tools installer failed with exit code $($proc.ExitCode)"
    }
    if ($proc.ExitCode -eq 3010) {
        Write-Warning "Visual Studio Build Tools installed, and Windows requested a reboot (exit code 3010)."
    }
}

# 4. Install LLVM 15.0.6 (for bindgen / flutter_rust_bridge)
Write-Host "`n[4/4] Checking LLVM/Clang..." -ForegroundColor Cyan
$llvmBin = "C:\Program Files\LLVM\bin\libclang.dll"
if (Test-Path $llvmBin) {
    Write-Host "LLVM already installed." -ForegroundColor Green
    [Environment]::SetEnvironmentVariable("LIBCLANG_PATH", "C:\Program Files\LLVM\bin", "User")
} else {
    $isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "LLVM installation requires Administrator privileges! Please right-click PowerShell -> 'Run as Administrator' and re-run this script."
    }
    winget install --id LLVM.LLVM --version 15.0.6 --accept-package-agreements --accept-source-agreements
    if (-not (Test-Path $llvmBin)) {
        Write-Warning "LLVM 15.0.6 not found at $llvmBin after winget. You can install it manually from https://github.com/llvm/llvm-project/releases/tag/llvmorg-15.0.6"
    } else {
        [Environment]::SetEnvironmentVariable("LIBCLANG_PATH", "C:\Program Files\LLVM\bin", "User")
    }
}

Write-Host "`nToolchain setup finished! Open a new PowerShell window and run .\scripts\build-windows.ps1" -ForegroundColor Green
