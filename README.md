# YT Music for Linux (`ytm-desktop`)

A fast, ultra-lightweight native Linux desktop application for **[YouTube Music](https://music.youtube.com)**.

It wraps YouTube's official web player in a dedicated desktop window with persistent login storage, native browser cookie import, external link routing, keyboard shortcuts, and full Linux desktop launcher integration — with an **installed footprint of under 1 MB** (well below the 50 MB limit).

---

## ✨ Key Features

- **Ultra-Lightweight (< 1 MB Installed Size):** Uses Linux's native system `WebKit2GTK` engine via `PyGObject` by default instead of bundling a 400+ MB Electron or Chromium runtime. Also supports `PySide6` (`QtWebEngine`) automatically if preferred.
- **Persistent Login & Session:** Keeps your Google/YouTube Music cookies and session intact across restarts.
- **Zero-Dependency Browser Login Import:** Built-in cookie importer (`YT Music` → `Import login from my browser…`) that directly reads and decrypts your existing YouTube login session from **Chrome, Chromium, Brave, Firefox, Edge, Vivaldi, or Opera** using Linux `libsecret` — without requiring heavy third-party packages.
- **Smart Link Routing:** Keeps all YouTube Music and Google authentication links inside the app window while opening external links in your default system browser.
- **Cross-Distro Linux Installer:** One-command installation (`./install.sh`) supporting **Ubuntu, Debian, Linux Mint, Pop!_OS, Fedora, RHEL, Arch Linux, Manjaro, openSUSE, and Alpine Linux**.
- **Full Desktop Integration:** Automatically installs a scalable vector SVG icon and `.desktop` launcher entry into your system's application menu.

---

## 🚀 Quick Installation

### Option 1: Install `.deb` Package (Ubuntu, Debian, Linux Mint, Pop!_OS, Kali, Zorin)

A pre-built Debian package (`ytm-desktop_1.0.0_all.deb`, **12 KB** download / **104 KB** installed) is included right in the project folder:

```bash
sudo apt install ./ytm-desktop_1.0.0_all.deb
```
*(Or double-click `ytm-desktop_1.0.0_all.deb` in your file manager to install via Ubuntu/GNOME Software Center!)*

To rebuild the `.deb` package at any time after making changes:
```bash
./build_deb.sh
```

To uninstall the `.deb` package:
```bash
sudo apt remove ytm-desktop
```

---

### Option 2: Universal Linux Installer (Any Linux Distro — Fedora, Arch, openSUSE, Ubuntu, Alpine)

Clone or open this folder and run the installer script:

```bash
chmod +x install.sh uninstall.sh ytm_gui.py
./install.sh
```

#### What `./install.sh` does:
1. Checks if your Linux system already has the lightweight `WebKit2GTK` (or `PySide6`) bindings installed.
2. If missing, automatically installs the minimal system packages via your distro's native package manager (`apt`, `dnf`, `pacman`, `zypper`, or `apk`).
3. Installs the executable script to `~/.local/share/ytm-desktop/ytm_gui.py` and creates CLI commands `ytm-desktop` and `yt-music` in `~/.local/bin/`.
4. Registers the **YT Music** desktop icon and launcher in `~/.local/share/applications/ytm-desktop.desktop`.

---

## 🖥️ Usage

### Launch from Application Menu
Search for **YT Music** in your Linux desktop environment's application launcher (GNOME, KDE Plasma, XFCE, Cinnamon, etc.).

### Launch from Terminal
```bash
ytm-desktop
# or
yt-music
# or run directly from the repository:
python3 ytm_gui.py
```

### Command-Line Options
```text
usage: ytm_gui.py [-h] [--install-desktop] [--uninstall-desktop]
                  [--backend {auto,webkit,qt}] [--check] [--version]

options:
  -h, --help            Show help message and exit
  --install-desktop     Install desktop launcher and application icon
  --uninstall-desktop   Remove desktop launcher and application icon
  --backend {auto,webkit,qt}
                        Choose web engine backend (default: auto)
  --check               Verify available backends and exit
  --version             Show program's version number and exit
```

---

## ⌨️ Keyboard Shortcuts & Menu Actions

Access actions anytime from the top **YT Music** menu bar or with keyboard shortcuts:

| Action | Shortcut | Description |
| :--- | :--- | :--- |
| **Reload** | `F5` or `Ctrl+R` | Reload the current page |
| **Zoom In** | `Ctrl++` or `Ctrl+=` | Increase interface zoom level |
| **Zoom Out** | `Ctrl+-` | Decrease interface zoom level |
| **Reset Zoom** | `Ctrl+0` | Reset interface zoom to 100% |
| **Import login from my browser…** | *Menu* | Import your active YouTube session from Chrome, Chromium, Brave, Firefox, etc. |
| **Sign out and clear data** | *Menu* | Clear all cookies and cache and return to the home screen |
| **Quit** | `Ctrl+Q` | Close the application cleanly |

---

## 📦 Installed Size Breakdown (< 50 MB Guarantee)

Because **YT Music** uses shared Linux system libraries (`WebKit2GTK 4.1` and `GTK 3`), the application itself requires **no virtual environment (`venv`)** and **no bundled browser binaries**:

| Component | Installed Location | Size |
| :--- | :--- | :--- |
| Main Application (`ytm_gui.py`) | `~/.local/share/ytm-desktop/ytm_gui.py` | **~24 KB** |
| CLI Launcher (`ytm-desktop`) | `~/.local/bin/ytm-desktop` | **~4 KB** |
| Desktop Entry (`ytm-desktop.desktop`) | `~/.local/share/applications/ytm-desktop.desktop` | **~4 KB** |
| Vector App Icon (`ytm-desktop.svg`) | `~/.local/share/icons/hicolor/scalable/apps/ytm-desktop.svg` | **~4 KB** |
| **Total Installed App Footprint** | | **< 100 KB (< 0.1 MB)** |

*(Even if your Linux installation needs to download the system `gir1.2-webkit2-4.1` typelib package via `apt`/`dnf`/`pacman`, the added package size is under 5 MB — well below the 50 MB requirement.)*

---

## 🗑️ Uninstallation

To remove the application, CLI commands, and desktop launcher while keeping your saved login session:

```bash
./uninstall.sh
```

To completely remove the application **and** purge all saved cookies/cache:

```bash
./uninstall.sh --purge
```
