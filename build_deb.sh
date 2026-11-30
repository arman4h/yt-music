#!/usr/bin/env bash
# YT Music — Debian (.deb) Package Builder
# Builds an ultra-lightweight .deb installer package (< 50 KB package, < 100 KB installed)

set -euo pipefail

APP_ID="ytm-desktop"
APP_NAME="YT Music"
APP_VERSION="1.0.0"
ARCH="all"
PKG_NAME="${APP_ID}_${APP_VERSION}_${ARCH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_ROOT="$(mktemp -d)"
PKG_DIR="${BUILD_ROOT}/${PKG_NAME}"
OUT_DEB="${SCRIPT_DIR}/${PKG_NAME}.deb"

trap 'rm -rf "${BUILD_ROOT}"' EXIT

echo "=================================================="
echo "  Building ${PKG_NAME}.deb"
echo "=================================================="

# Create Debian package directory structure
mkdir -p "${PKG_DIR}/DEBIAN"
mkdir -p "${PKG_DIR}/usr/bin"
mkdir -p "${PKG_DIR}/usr/lib/${APP_ID}"
mkdir -p "${PKG_DIR}/usr/share/applications"
mkdir -p "${PKG_DIR}/usr/share/icons/hicolor/scalable/apps"
mkdir -p "${PKG_DIR}/usr/share/doc/${APP_ID}"

# 1. Copy main application script
cp -f "${SCRIPT_DIR}/ytm_gui.py" "${PKG_DIR}/usr/lib/${APP_ID}/ytm_gui.py"
chmod 0755 "${PKG_DIR}/usr/lib/${APP_ID}/ytm_gui.py"

# 2. Create /usr/bin/ytm-desktop launcher and /usr/bin/yt-music symlink
cat > "${PKG_DIR}/usr/bin/${APP_ID}" <<'EOF'
#!/usr/bin/env bash
if [ -x "/usr/bin/python3" ]; then
    exec /usr/bin/python3 /usr/lib/ytm-desktop/ytm_gui.py "$@"
else
    exec python3 /usr/lib/ytm-desktop/ytm_gui.py "$@"
fi
EOF
chmod 0755 "${PKG_DIR}/usr/bin/${APP_ID}"
ln -sf "${APP_ID}" "${PKG_DIR}/usr/bin/yt-music"

# 3. Create system icon
cat > "${PKG_DIR}/usr/share/icons/hicolor/scalable/apps/${APP_ID}.svg" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <circle cx="64" cy="64" r="60" fill="#FF0033"/>
  <circle cx="64" cy="64" r="36" fill="none" stroke="#FFFFFF" stroke-width="5"/>
  <polygon points="55,47 82,64 55,81" fill="#FFFFFF"/>
</svg>
EOF
chmod 0644 "${PKG_DIR}/usr/share/icons/hicolor/scalable/apps/${APP_ID}.svg"

# 4. Create desktop entry
cat > "${PKG_DIR}/usr/share/applications/${APP_ID}.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=${APP_NAME}
GenericName=Music Player
Comment=YouTube Music Desktop Player
Exec=/usr/bin/${APP_ID}
Icon=${APP_ID}
Categories=AudioVideo;Audio;Player;Music;
Keywords=YouTube;Music;Streaming;Audio;Player;
Terminal=false
StartupWMClass=${APP_ID}
StartupNotify=true
EOF
chmod 0644 "${PKG_DIR}/usr/share/applications/${APP_ID}.desktop"

# 5. Copy documentation
if [ -f "${SCRIPT_DIR}/README.md" ]; then
    cp -f "${SCRIPT_DIR}/README.md" "${PKG_DIR}/usr/share/doc/${APP_ID}/README.md"
    chmod 0644 "${PKG_DIR}/usr/share/doc/${APP_ID}/README.md"
fi

# Calculate installed size in KB
INSTALLED_KB="$(du -sk "${PKG_DIR}/usr" | cut -f1)"

# 6. Create DEBIAN/control
cat > "${PKG_DIR}/DEBIAN/control" <<EOF
Package: ${APP_ID}
Version: ${APP_VERSION}
Section: sound
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_KB}
Depends: python3, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gir1.2-soup-3.0
Recommends: python3-cryptography, gir1.2-secret-1
Maintainer: YT Music Desktop <ytm-desktop@localhost>
Homepage: https://music.youtube.com
Description: Lightweight Linux Desktop Player for YouTube Music
 YT Music (ytm-desktop) wraps YouTube Music's official web player in a dedicated,
 native Linux desktop window using system WebKit2GTK.
 .
 Features persistent login sessions, one-click browser login cookie import
 (Chrome, Chromium, Brave, Firefox, Edge, Vivaldi, Opera), keyboard shortcuts,
 external link routing, and native desktop integration under 1 MB installed.
EOF
chmod 0644 "${PKG_DIR}/DEBIAN/control"

# 7. Create DEBIAN/postinst and DEBIAN/postrm
cat > "${PKG_DIR}/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/postinst"

cat > "${PKG_DIR}/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/postrm"

# Fix permissions across package tree
find "${PKG_DIR}" -type d -exec chmod 0755 {} +

# Build the .deb package
dpkg-deb --root-owner-group --build "${PKG_DIR}" "${OUT_DEB}"

DEB_SIZE="$(du -sh "${OUT_DEB}" | cut -f1)"

echo ""
echo "=================================================="
echo "  Successfully built: ${OUT_DEB}"
echo "  .deb file size    : ${DEB_SIZE}"
echo "  Installed size    : ${INSTALLED_KB} KB (< 0.1 MB, limit: 50 MB)"
echo "=================================================="
echo "  To install on Ubuntu / Debian / Mint / Pop!_OS:"
echo "    sudo apt install ./${PKG_NAME}.deb"
echo "    # or: sudo dpkg -i ${PKG_NAME}.deb"
echo "=================================================="
