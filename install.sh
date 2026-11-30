#!/usr/bin/env bash
# YT Music — Cross-Platform Linux Installer
# Supports Debian/Ubuntu/Mint/Pop!_OS, Fedora/RHEL, Arch/Manjaro, openSUSE, Alpine
# Installed application footprint: < 1 MB (well under the 50 MB limit)

set -euo pipefail

APP_ID="ytm-desktop"
APP_NAME="YT Music"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

BIN_DIR="${HOME}/.local/bin"
SHARE_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/${APP_ID}"
APPS_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/scalable/apps"

echo "=================================================="
echo "  Installing ${APP_NAME} for Linux"
echo "=================================================="

check_backend() {
    local py="$1"
    "$py" -c '
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Soup", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, Soup, WebKit2
' >/dev/null 2>&1
}

check_pyside6() {
    local py="$1"
    "$py" -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1
}

install_system_deps() {
    echo "[*] Checking system WebKit2GTK dependencies..."
    if command -v apt-get >/dev/null 2>&1; then
        echo "[*] Detected Debian/Ubuntu-based system (apt)."
        sudo apt-get update -y
        sudo apt-get install -y python3 python3-gi python3-cryptography \
            gir1.2-gtk-3.0 gir1.2-webkit2-4.1 gir1.2-soup-3.0 gir1.2-secret-1
    elif command -v dnf >/dev/null 2>&1; then
        echo "[*] Detected Fedora/RHEL-based system (dnf)."
        sudo dnf install -y python3 python3-gobject python3-cryptography \
            gtk3 webkit2gtk4.1 libsoup3 libsecret
    elif command -v pacman >/dev/null 2>&1; then
        echo "[*] Detected Arch-based system (pacman)."
        sudo pacman -S --needed --noconfirm python python-gobject python-cryptography \
            gtk3 webkit2gtk-4.1 libsoup3 libsecret
    elif command -v zypper >/dev/null 2>&1; then
        echo "[*] Detected openSUSE system (zypper)."
        sudo zypper install -y python3 python3-gobject python3-cryptography \
            typelib-1_0-Gtk-3_0 typelib-1_0-WebKit2-4_1 typelib-1_0-Soup-3_0 typelib-1_0-Secret-1
    elif command -v apk >/dev/null 2>&1; then
        echo "[*] Detected Alpine Linux (apk)."
        sudo apk add python3 py3-gobject3 py3-cryptography gtk+3.0 webkit2gtk-4.1 libsoup3 libsecret
    else
        echo "[!] Could not detect a supported package manager."
        echo "    Please install Python 3, PyGObject (GTK3), and WebKit2GTK 4.1 manually."
        exit 1
    fi
}

# Prefer system /usr/bin/python3 for native GI/WebKit2GTK bindings (< 1 MB footprint)
PYTHON_BIN=""
if [ -x "/usr/bin/python3" ] && check_backend "/usr/bin/python3"; then
    PYTHON_BIN="/usr/bin/python3"
    echo "[✓] Native Linux WebKit2GTK backend found via /usr/bin/python3."
elif command -v python3 >/dev/null 2>&1 && check_backend "$(command -v python3)"; then
    PYTHON_BIN="$(command -v python3)"
    echo "[✓] Native Linux WebKit2GTK backend found via ${PYTHON_BIN}."
elif command -v python3 >/dev/null 2>&1 && check_pyside6 "$(command -v python3)"; then
    PYTHON_BIN="$(command -v python3)"
    echo "[✓] PySide6 QtWebEngine backend found via ${PYTHON_BIN}."
else
    install_system_deps
    if [ -x "/usr/bin/python3" ] && check_backend "/usr/bin/python3"; then
        PYTHON_BIN="/usr/bin/python3"
    else
        PYTHON_BIN="$(command -v python3)"
    fi
fi

# Create application directories
mkdir -p "${BIN_DIR}" "${SHARE_DIR}" "${APPS_DIR}" "${ICON_DIR}"

# Copy application script
cp -f "${SCRIPT_DIR}/ytm_gui.py" "${SHARE_DIR}/ytm_gui.py"
chmod +x "${SHARE_DIR}/ytm_gui.py"

# Create lightweight CLI launcher in ~/.local/bin/ytm-desktop
cat > "${BIN_DIR}/${APP_ID}" <<EOF
#!/usr/bin/env bash
exec "${PYTHON_BIN}" "${SHARE_DIR}/ytm_gui.py" "\$@"
EOF
chmod +x "${BIN_DIR}/${APP_ID}"

# Also create 'yt-music' alias command for convenience
ln -sf "${BIN_DIR}/${APP_ID}" "${BIN_DIR}/yt-music"

# Install desktop entry and icon
"${PYTHON_BIN}" "${SHARE_DIR}/ytm_gui.py" --install-desktop

# Update desktop database & icon cache if utilities exist
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
fi

INSTALLED_SIZE="$(du -sh "${SHARE_DIR}" | cut -f1)"

echo ""
echo "=================================================="
echo "  ${APP_NAME} installed successfully!"
echo "=================================================="
echo "  Installed app size : ${INSTALLED_SIZE} (Limit: < 50 MB)"
echo "  Executable path    : ${BIN_DIR}/${APP_ID} (or 'yt-music')"
echo "  Desktop launcher   : ${APPS_DIR}/${APP_ID}.desktop"
echo ""
echo "  You can now launch '${APP_NAME}' from your Linux application menu"
echo "  or by running: ${APP_ID}"
echo "=================================================="
