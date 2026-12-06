#!/usr/bin/env python3
"""
Apply CS Connect branding and self-hosted server configuration to the RustDesk client source.
Usage:
    python scripts/apply-branding.py
"""

import json
import math
import os
import re
import shutil
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANDING_DIR = ROOT / "branding"
CLIENT_DIR = ROOT / "client"
CONFIG_FILE = BRANDING_DIR / "cs-connect.json"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def make_png_bytes(width: int, height: int, rgba_bytes: bytes) -> bytes:
    """Encode raw RGBA pixels into a valid PNG byte stream (pure Python)."""
    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        c = chunk_type + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type None
        raw.extend(rgba_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def render_brand_icon_rgba(size: int, primary_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int], dark_rgb: tuple[int, int, int]) -> bytes:
    """Render a crisp rounded-square CS Connect icon with gradient, ring, and nodes."""
    pixels = bytearray(size * size * 4)
    radius = size * 0.22
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    half = size / 2.0
    inner = half - radius
    ring_r = size * 0.31
    ring_w = max(1.5, size * 0.045)
    node_r = max(1.8, size * 0.055)

    # Two network nodes on the ring (top-left and bottom-right)
    n1x, n1y = cx - ring_r * 0.72, cy - ring_r * 0.72
    n2x, n2y = cx + ring_r * 0.72, cy + ring_r * 0.72

    for y in range(size):
        for x in range(size):
            # Signed distance to rounded rectangle
            dx = abs(x - cx) - inner
            dy = abs(y - cy) - inner
            dist_rect = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - radius

            alpha = max(0.0, min(1.0, 0.5 - dist_rect))
            if alpha <= 0.0:
                continue

            # Diagonal gradient from dark -> primary -> accent
            t = (x + y) / (2.0 * max(1, size - 1))
            if t < 0.5:
                k = t * 2.0
                r = dark_rgb[0] * (1 - k) + primary_rgb[0] * k
                g = dark_rgb[1] * (1 - k) + primary_rgb[1] * k
                b = dark_rgb[2] * (1 - k) + primary_rgb[2] * k
            else:
                k = (t - 0.5) * 2.0
                r = primary_rgb[0] * (1 - k) + accent_rgb[0] * k
                g = primary_rgb[1] * (1 - k) + accent_rgb[1] * k
                b = primary_rgb[2] * (1 - k) + accent_rgb[2] * k

            # Ring overlay
            d_center = math.hypot(x - cx, y - cy)
            d_ring = abs(d_center - ring_r)
            if d_ring < ring_w:
                ring_a = max(0.0, min(1.0, (ring_w - d_ring) * 1.2)) * 0.9
                r = r * (1 - ring_a) + 255 * ring_a
                g = g * (1 - ring_a) + 255 * ring_a
                b = b * (1 - ring_a) + 255 * ring_a

            # Inner dot / bridge center
            if d_center < size * 0.13:
                dot_a = max(0.0, min(1.0, (size * 0.13 - d_center) * 1.2)) * 0.95
                r = r * (1 - dot_a) + 255 * dot_a
                g = g * (1 - dot_a) + 255 * dot_a
                b = b * (1 - dot_a) + 255 * dot_a

            # Accent nodes
            for nx, ny, nr, ng, nb in [(n1x, n1y, 0, 229, 255), (n2x, n2y, 255, 255, 255)]:
                dn = math.hypot(x - nx, y - ny)
                if dn < node_r:
                    na = max(0.0, min(1.0, (node_r - dn) * 1.2))
                    r = r * (1 - na) + nr * na
                    g = g * (1 - na) + ng * na
                    b = b * (1 - na) + nb * na

            idx = (y * size + x) * 4
            pixels[idx] = int(max(0, min(255, r)))
            pixels[idx + 1] = int(max(0, min(255, g)))
            pixels[idx + 2] = int(max(0, min(255, b)))
            pixels[idx + 3] = int(max(0, min(255, alpha * 255)))

    return bytes(pixels)


def make_ico_bytes(png_entries: list[tuple[int, bytes]]) -> bytes:
    """Pack multiple PNG images (size, png_bytes) into a Windows .ico file."""
    count = len(png_entries)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    directory = bytearray()
    payload = bytearray()

    for size, png_data in png_entries:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        directory.extend(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png_data), offset))
        payload.extend(png_data)
        offset += len(png_data)

    return header + bytes(directory) + bytes(payload)


def replace_regex(path: Path, pattern: str, replacement: str, label: str) -> None:
    if not path.exists():
        print(f"  [SKIP] {path.relative_to(ROOT)} not found")
        return
    text = path.read_text(encoding="utf-8")
    new_text, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
    if count == 0:
        print(f"  [WARN] No match for {label} in {path.relative_to(ROOT)}")
    else:
        path.write_text(new_text, encoding="utf-8")
        print(f"  [OK]   Updated {label} ({count} match) in {path.relative_to(ROOT)}")


def generate_icons(cfg: dict) -> None:
    print("\n1) Generating and installing CS Connect icons...")
    theme = cfg["theme"]
    primary = hex_to_rgb(theme["primaryHex"])
    accent = hex_to_rgb(theme["accentHex"])
    dark = hex_to_rgb(theme["darkBgHex"])

    custom_png = BRANDING_DIR / "logo.png"
    png_by_size: dict[int, bytes] = {}

    if custom_png.exists():
        try:
            from PIL import Image
            import io
            img = Image.open(custom_png).convert("RGBA")
            for s in (16, 32, 48, 64, 128, 256):
                buf = io.BytesIO()
                img.resize((s, s), Image.Resampling.LANCZOS).save(buf, format="PNG")
                png_by_size[s] = buf.getvalue()
            print("  [OK]   Loaded custom branding/logo.png via Pillow")
        except ImportError:
            print("  [WARN] Pillow not installed; falling back to built-in CS Connect icon renderer")

    if not png_by_size:
        for s in (16, 32, 48, 64, 128, 256):
            rgba = render_brand_icon_rgba(s, primary, accent, dark)
            png_by_size[s] = make_png_bytes(s, s, rgba)

    ico_data = make_ico_bytes([(s, png_by_size[s]) for s in (16, 32, 48, 64, 128, 256)])

    # Save generated icons into branding/generated/
    gen_dir = BRANDING_DIR / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "app_icon.ico").write_bytes(ico_data)
    (gen_dir / "icon_256.png").write_bytes(png_by_size[256])

    # Copy icons into RustDesk client locations
    ico_targets = [
        CLIENT_DIR / "flutter" / "windows" / "runner" / "resources" / "app_icon.ico",
        CLIENT_DIR / "res" / "icon.ico",
        CLIENT_DIR / "res" / "tray-icon.ico",
    ]
    for target in ico_targets:
        if target.parent.exists():
            target.write_bytes(ico_data)
            print(f"  [OK]   Wrote {target.relative_to(ROOT)}")

    png_targets = {
        CLIENT_DIR / "res" / "32x32.png": 32,
        CLIENT_DIR / "res" / "64x64.png": 64,
        CLIENT_DIR / "res" / "128x128.png": 128,
        CLIENT_DIR / "res" / "128x128@2x.png": 256,
        CLIENT_DIR / "res" / "icon.png": 256,
    }
    for target, size in png_targets.items():
        if target.parent.exists():
            target.write_bytes(png_by_size[size])
            print(f"  [OK]   Wrote {target.relative_to(ROOT)}")

    svg_src = BRANDING_DIR / "logo.svg"
    if svg_src.exists():
        for svg_target in [
            CLIENT_DIR / "flutter" / "assets" / "icon.svg",
            CLIENT_DIR / "res" / "logo.svg",
            CLIENT_DIR / "res" / "logo-header.svg",
            CLIENT_DIR / "res" / "scalable.svg",
        ]:
            if svg_target.parent.exists():
                shutil.copyfile(svg_src, svg_target)
                print(f"  [OK]   Copied logo.svg -> {svg_target.relative_to(ROOT)}")


def patch_sources(cfg: dict) -> None:
    print("\n2) Patching RustDesk client sources for CS Connect...")
    app_name = cfg["appName"]
    binary_name = cfg["binaryName"]
    company_name = cfg["companyName"]
    file_desc = cfg["fileDescription"]
    copyright_str = cfg["copyright"]
    servers = cfg["server"]["rendezvousServers"]
    pub_key = cfg["server"]["publicKey"]

    # 2a. libs/hbb_common/src/config.rs
    config_rs = CLIENT_DIR / "libs" / "hbb_common" / "src" / "config.rs"
    replace_regex(
        config_rs,
        r'pub static ref APP_NAME: RwLock<String> = RwLock::new\("[^"]*"\.to_owned\(\)\);',
        f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{app_name}".to_owned());',
        "APP_NAME",
    )

    servers_literal = ", ".join(f'"{s}"' for s in servers)
    replace_regex(
        config_rs,
        r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^\]]*\];',
        f'pub const RENDEZVOUS_SERVERS: &[&str] = &[{servers_literal}];',
        "RENDEZVOUS_SERVERS",
    )
    replace_regex(
        config_rs,
        r'pub const RS_PUB_KEY: &str = "[^"]*";',
        f'pub const RS_PUB_KEY: &str = "{pub_key}";',
        "RS_PUB_KEY",
    )

    # 2b. flutter/windows/runner/Runner.rc
    runner_rc = CLIENT_DIR / "flutter" / "windows" / "runner" / "Runner.rc"
    replace_regex(runner_rc, r'VALUE "CompanyName", "[^"]*"', f'VALUE "CompanyName", "{company_name}"', "CompanyName")
    replace_regex(runner_rc, r'VALUE "FileDescription", "[^"]*"', f'VALUE "FileDescription", "{file_desc}"', "FileDescription")
    replace_regex(runner_rc, r'VALUE "InternalName", "[^"]*"', f'VALUE "InternalName", "{binary_name}"', "InternalName")
    replace_regex(runner_rc, r'VALUE "LegalCopyright", "[^"]*"', f'VALUE "LegalCopyright", "{copyright_str}"', "LegalCopyright")
    replace_regex(runner_rc, r'VALUE "OriginalFilename", "[^"]*"', f'VALUE "OriginalFilename", "{binary_name}.exe"', "OriginalFilename")
    replace_regex(runner_rc, r'VALUE "ProductName", "[^"]*"', f'VALUE "ProductName", "{app_name}"', "ProductName")

    # 2c. flutter/windows/runner/main.cpp
    main_cpp = CLIENT_DIR / "flutter" / "windows" / "runner" / "main.cpp"
    replace_regex(
        main_cpp,
        r'std::wstring app_name = L"[^"]*";',
        f'std::wstring app_name = L"{app_name}";',
        "fallback app_name",
    )

    # 2d. flutter/windows/CMakeLists.txt
    cmake_lists = CLIENT_DIR / "flutter" / "windows" / "CMakeLists.txt"
    replace_regex(
        cmake_lists,
        r'set\(BINARY_NAME "[^"]*"\)',
        f'set(BINARY_NAME "{binary_name}")',
        "BINARY_NAME",
    )

    # 2e. build.py
    build_py = CLIENT_DIR / "build.py"
    replace_regex(
        build_py,
        r"hbb_name = '[^']*' \+ \('\.exe' if windows else ''\)",
        f"hbb_name = '{binary_name}' + ('.exe' if windows else '')",
        "hbb_name",
    )

    # 2f. src/platform/windows.rs message box caption
    win_rs = CLIENT_DIR / "src" / "platform" / "windows.rs"
    replace_regex(
        win_rs,
        r'let caption = "[^"]*"',
        f'let caption = "{app_name}"',
        "Windows MessageBox caption",
    )

    # 2g. libs/portable/Cargo.toml single-file exe metadata
    portable_toml = CLIENT_DIR / "libs" / "portable" / "Cargo.toml"
    replace_regex(portable_toml, r'^description = "[^"]*"', f'description = "{file_desc}"', "portable description")
    replace_regex(portable_toml, r'^LegalCopyright = "[^"]*"', f'LegalCopyright = "{copyright_str}"', "portable LegalCopyright")
    replace_regex(portable_toml, r'^ProductName = "[^"]*"', f'ProductName = "{app_name}"', "portable ProductName")
    replace_regex(portable_toml, r'^OriginalFilename = "[^"]*"', f'OriginalFilename = "{app_name}-Setup.exe"', "portable OriginalFilename")
    replace_regex(portable_toml, r'^FileDescription = "[^"]*"', f'FileDescription = "{file_desc}"', "portable FileDescription")


def hex_to_dart(hex_color: str, alpha: str = "FF") -> str:
    return f"0x{alpha}{hex_color.lstrip('#').upper()}"


def patch_flutter_ui(cfg: dict) -> None:
    print("\n3) Applying Sky Blue theme & CS Connect UI branding to Flutter...")
    display_name = cfg.get("displayName", cfg["appName"])
    company_name = cfg["companyName"]
    website = cfg["website"]
    theme = cfg["theme"]

    primary_dart = hex_to_dart(theme["primaryHex"])
    primary50_dart = hex_to_dart(theme["primaryHex"], "77")
    primary80_dart = hex_to_dart(theme["primaryHex"], "AA")
    accent_dart = hex_to_dart(theme["accentHex"])
    dark_dart = hex_to_dart(theme["darkBgHex"])
    light_bg_dart = hex_to_dart(theme.get("lightBgHex", "#F0F9FF"))

    # 3a. Flutter theme colors in client/flutter/lib/common.dart
    common_dart = CLIENT_DIR / "flutter" / "lib" / "common.dart"
    if common_dart.exists():
        replace_regex(common_dart, r'static const Color grayBg = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color grayBg = Color({light_bg_dart});', "MyTheme.grayBg")
        replace_regex(common_dart, r'static const Color accent = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color accent = Color({primary_dart});', "MyTheme.accent")
        replace_regex(common_dart, r'static const Color accent50 = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color accent50 = Color({primary50_dart});', "MyTheme.accent50")
        replace_regex(common_dart, r'static const Color accent80 = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color accent80 = Color({primary80_dart});', "MyTheme.accent80")
        replace_regex(common_dart, r'static const Color idColor = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color idColor = Color({primary_dart});', "MyTheme.idColor")
        replace_regex(common_dart, r'static const Color button = Color\(0x[0-9A-Fa-f]{8}\);', f'static const Color button = Color({dark_dart});', "MyTheme.button")

        # 3b. Brand header widget inside _LogoState (replaces empty Offstage with CS Connect + Codehub Software banner)
        text = common_dart.read_text(encoding="utf-8")
        marker_start = "// CSCONNECT_BRAND_HEADER_START"
        marker_end = "// CSCONNECT_BRAND_HEADER_END"
        brand_header_widget = (
            f"        {marker_start}\n"
            f"        return Container(\n"
            f"          margin: const EdgeInsets.fromLTRB(12, 12, 12, 4),\n"
            f"          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),\n"
            f"          decoration: BoxDecoration(\n"
            f"            gradient: const LinearGradient(\n"
            f"              colors: [Color({dark_dart}), Color({primary_dart}), Color({accent_dart})],\n"
            f"              begin: Alignment.topLeft,\n"
            f"              end: Alignment.bottomRight,\n"
            f"            ),\n"
            f"            borderRadius: BorderRadius.circular(12),\n"
            f"          ),\n"
            f"          child: Row(\n"
            f"            children: [\n"
            f"              SvgPicture.asset('assets/icon.svg', width: 34, height: 34),\n"
            f"              const SizedBox(width: 10),\n"
            f"              Expanded(\n"
            f"                child: Column(\n"
            f"                  crossAxisAlignment: CrossAxisAlignment.start,\n"
            f"                  mainAxisSize: MainAxisSize.min,\n"
            f"                  children: const [\n"
            f"                    Text(\n"
            f"                      '{display_name}',\n"
            f"                      style: TextStyle(\n"
            f"                        color: Colors.white,\n"
            f"                        fontSize: 16,\n"
            f"                        fontWeight: FontWeight.w700,\n"
            f"                        letterSpacing: 0.2,\n"
            f"                      ),\n"
            f"                    ),\n"
            f"                    Text(\n"
            f"                      '{company_name}',\n"
            f"                      style: TextStyle(\n"
            f"                        color: Color(0xFFE0F2FE),\n"
            f"                        fontSize: 11,\n"
            f"                        fontWeight: FontWeight.w500,\n"
            f"                      ),\n"
            f"                    ),\n"
            f"                  ],\n"
            f"                ),\n"
            f"              ),\n"
            f"            ],\n"
            f"          ),\n"
            f"        );\n"
            f"        {marker_end}"
        )

        if marker_start in text and marker_end in text:
            new_text = re.sub(
                rf"[ \t]*{re.escape(marker_start)}[\s\S]*?{re.escape(marker_end)}",
                brand_header_widget,
                text,
            )
            common_dart.write_text(new_text, encoding="utf-8")
            print("  [OK]   Updated CS Connect brand header in client\\flutter\\lib\\common.dart")
        else:
            target_offstage = "        return const Offstage();\n      },\n    );\n  }\n}\n\n// max 300 x 60"
            if target_offstage in text:
                new_text = text.replace(
                    target_offstage,
                    brand_header_widget + "\n      },\n    );\n  }\n}\n\n// max 300 x 60",
                    1,
                )
                common_dart.write_text(new_text, encoding="utf-8")
                print("  [OK]   Injected CS Connect brand header into client\\flutter\\lib\\common.dart")
            else:
                print("  [WARN] Could not locate _LogoState Offstage in client\\flutter\\lib\\common.dart")

    # 3c. Sky Blue TitleBar gradient
    titlebar_dart = CLIENT_DIR / "flutter" / "lib" / "desktop" / "widgets" / "titlebar_widget.dart"
    if titlebar_dart.exists():
        replace_regex(titlebar_dart, r'const sidebarColor = Color\(0x[0-9A-Fa-f]{8}\);', f'const sidebarColor = Color({dark_dart});', "sidebarColor")
        replace_regex(titlebar_dart, r'const backgroundStartColor = Color\(0x[0-9A-Fa-f]{8}\);', f'const backgroundStartColor = Color({dark_dart});', "backgroundStartColor")
        replace_regex(titlebar_dart, r'const backgroundEndColor = Color\(0x[0-9A-Fa-f]{8}\);', f'const backgroundEndColor = Color({primary_dart});', "backgroundEndColor")

    # 3d. Sky Blue Home Page borderColor
    home_dart = CLIENT_DIR / "flutter" / "lib" / "desktop" / "pages" / "desktop_home_page.dart"
    if home_dart.exists():
        replace_regex(home_dart, r'const borderColor = Color\(0x[0-9A-Fa-f]{8}\);', f'const borderColor = Color({primary_dart});', "home borderColor")

    # 3e. Replace rustdesk.com links with company website
    conn_dart = CLIENT_DIR / "flutter" / "lib" / "desktop" / "pages" / "connection_page.dart"
    if conn_dart.exists():
        replace_regex(conn_dart, r'const url = "https://rustdesk\.com/pricing";', f'const url = "{website}";', "connection_page website url")

    config_rs = CLIENT_DIR / "libs" / "hbb_common" / "src" / "config.rs"
    if config_rs.exists():
        replace_regex(config_rs, r'pub const LINK_DOCS_HOME: &str = "[^"]*";', f'pub const LINK_DOCS_HOME: &str = "{website}";', "LINK_DOCS_HOME")
        replace_regex(
            config_rs,
            r'keys::OPTION_VIEW_STYLE => self\.get_string\(key, "original", vec!\["adaptive"\]\),',
            'keys::OPTION_VIEW_STYLE => self.get_string(key, "adaptive", vec!["original"]),',
            "default view_style (adaptive/fixed screen)",
        )


def main() -> None:
    if not CONFIG_FILE.exists():
        raise SystemExit(f"Missing config file: {CONFIG_FILE}")
    if not CLIENT_DIR.exists():
        raise SystemExit(f"Missing client/ directory: {CLIENT_DIR}")

    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    print(f"Applying branding for: {cfg.get('displayName', cfg['appName'])} ({cfg['binaryName']}.exe)")
    print(f"Company / Website:     {cfg['companyName']} ({cfg['website']})")
    print(f"Rendezvous Server(s):  {', '.join(cfg['server']['rendezvousServers'])}")

    generate_icons(cfg)
    patch_sources(cfg)
    patch_flutter_ui(cfg)

    print("\nDone! CS Connect Sky Blue branding applied successfully.")
    if "REPLACE_WITH_YOUR" in cfg["server"]["publicKey"]:
        print("NOTE: server.publicKey is still a placeholder in branding/cs-connect.json.")
        print("      Once your VPS is running, update branding/cs-connect.json and re-run this script.")


if __name__ == "__main__":
    main()
