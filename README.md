# CS Connect — Open-Source Remote Desktop by Codehub Software

**CS Connect** (by [Codehub Software](https://codehubsoftware.com)) is an open-source, self-hosted Windows remote desktop client derived from [RustDesk](https://github.com/rustdesk/rustdesk) (`1.5.4`) under the **AGPL-3.0** license.

## Features
- Remote screen sharing & mouse/keyboard control (ID & Password)
- Unattended access (permanent password + Windows Service)
- File transfer & clipboard synchronization
- Private self-hosted ID (`hbbs`) & Relay (`hbbr`) server (`csconnect.quizlanka.lk`)

## Project Structure

```text
csconnect/
├── .github/workflows/
│   └── release-windows.yml      # Automated Windows x64 build & SignPath code signing
├── branding/
│   ├── cs-connect.json          # Brand name, executable name, server host & public key
│   ├── logo.svg                 # Vector brand logo (drop a custom logo.png here anytime)
│   └── generated/               # Auto-generated .ico and .png assets
├── server/
│   ├── docker-compose.yml       # Self-hosted hbbs + hbbr relay server
│   ├── setup-vps.sh             # One-click Ubuntu/Debian VPS installer
│   └── .env.example             # Server host config template
└── scripts/
    ├── apply-branding.py        # Applies branding/cs-connect.json + icons to upstream RustDesk
    ├── setup-windows-toolchain.ps1  # Installs local Windows build toolchain onto D:\dev-tools
    ├── build-windows.ps1        # Compiles dist/windows-x64/csconnect.exe
    └── pack-single-exe.ps1      # Packs dist/CSConnect-Setup.exe
```

## Code Signing Policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

- **Committers & Reviewers**: Maintainers of [`posmasterslk-a11y/csconnect`](https://github.com/posmasterslk-a11y/csconnect).
- **Approvers**: Repository administrators who review release tags prior to signing.
- **Build Integrity**: Signed Windows binaries are built exclusively via public GitHub Actions workflows from this repository and upstream RustDesk `1.5.4`.

## Privacy Policy

CSConnect does not collect, sell, or transmit telemetry or personal user data to third parties. Remote desktop sessions connect directly peer-to-peer (encrypted end-to-end) or through the configured self-hosted relay server (`csconnect.quizlanka.lk`) with end-to-end encryption.

## Local Windows Build

1. Clone upstream RustDesk `1.5.4` into `client/`:
   ```powershell
   git clone --depth 1 --branch 1.5.4 --recurse-submodules --shallow-submodules https://github.com/rustdesk/rustdesk.git client
   ```
2. Run the toolchain setup (Administrator PowerShell):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows-toolchain.ps1
   ```
3. Build & pack single-file `CSConnect-Setup.exe`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\build-windows.ps1
   powershell -ExecutionPolicy Bypass -File .\scripts\pack-single-exe.ps1
   ```

## License

CSConnect is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)** — see [LICENSE](LICENSE).
