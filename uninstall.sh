#!/usr/bin/env bash
# YT Music — Uninstaller for Linux

set -euo pipefail

APP_ID="ytm-desktop"
APP_NAME="YT Music"

BIN_DIR="${HOME}/.local/bin"
SHARE_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/${APP_ID}"
CACHE_DIR="${XDG_CACHE_HOME:-${HOME}/.cache}/${APP_ID}"
APPS_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
ICON_FILE="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/scalable/apps/${APP_ID}.svg"

echo "=================================================="
echo "  Uninstalling ${APP_NAME}"
echo "=================================================="

rm -f "${BIN_DIR}/${APP_ID}" "${BIN_DIR}/yt-music"
rm -f "${APPS_DIR}/${APP_ID}.desktop"
rm -f "${ICON_FILE}"
for sz in 48 64 128 256 512; do
    rm -f "${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/${sz}x${sz}/apps/${APP_ID}.png"
done
rm -rf "${SHARE_DIR}/ytm_gui.py"

if [ "${1:-}" = "--purge" ]; then
    echo "[*] Purging user profile, cookies, and cache..."
    rm -rf "${SHARE_DIR}" "${CACHE_DIR}"
else
    echo "[i] Kept user login data in ${SHARE_DIR} (pass --purge to remove login data & cache)."
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi

echo "[✓] ${APP_NAME} has been uninstalled."
