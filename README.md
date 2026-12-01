# YT Music for Linux (`ytm-desktop`)

A fast, ultra-lightweight native Linux desktop application for **[YouTube Music](https://music.youtube.com)**.

It wraps YouTube's official web player in a dedicated desktop window with persistent login storage, native browser cookie import, external link routing, keyboard shortcuts, and full Linux desktop launcher integration — with an **installed footprint of ~104 KB (< 0.1 MB)**, well below the 50 MB limit.

---

## ✨ Key Features

- **Ultra-Lightweight (< 1 MB Installed Size):** Uses Linux's native system `WebKit2GTK` engine via `PyGObject` by default instead of bundling a 400+ MB Electron or Chromium runtime. Also supports `PySide6` (`QtWebEngine`) automatically if preferred.
- **Ready-to-Install `.deb` Package & Universal Installer:** Install system-wide via the included `ytm-desktop_1.0.0_all.deb` package on Debian/Ubuntu-based systems, or use `./install.sh` on any Linux distribution.
- **Persistent Login & Session:** Keeps your Google/YouTube Music cookies and session intact across restarts.
- **Zero-Dependency Browser Login Import:** Built-in cookie importer (`YT Music` → `Import login from my browser…`) that directly reads and decrypts your existing YouTube login session from **Chrome, Chromium, Brave, Firefox, Edge, Vivaldi, or Opera** using Linux `libsecret` — without requiring heavy third-party packages.
- **Privacy First (No Camera / Microphone Probing):** Explicitly disables WebRTC `MediaStream` device probing and blocks camera/microphone permission requests so your webcam is never triggered.
- **Smart Link Routing:** Keeps all YouTube Music and Google authentication links inside the app window while opening external links in your default system browser.
- **Full Desktop Integration:** Automatically installs a scalable vector SVG icon and `.desktop` launcher entry into your system's application menu.

---

## 🚀 Installation

### Method 1: Install from `.deb` File (Recommended for Ubuntu, Debian, Linux Mint, Pop!_OS, Zorin, Kali)

A pre-built `.deb` package (`ytm-desktop_1.0.0_all.deb`) is included in the repository.

#### Install via Terminal (`apt`)
```bash
sudo apt install ./ytm-desktop_1.0.0_all.deb
```
*(Using `apt install` automatically installs any required system dependencies if they are not already present.)*

#### Install via `dpkg`
```bash
sudo dpkg -i ytm-desktop_1.0.0_all.deb
sudo apt-get install -f -y
```

#### Install via GUI
Double-click `ytm-desktop_1.0.0_all.deb` in your file manager to open and install it with your system's Software Center / Package Installer.

#### Rebuild the `.deb` File (Optional)
If you modify `ytm_gui.py` and want to generate a fresh `.deb` package:
```bash
chmod +x build_deb.sh
./build_deb.sh
```

---

### Method 2: Universal Linux Installer (`install.sh` — Fedora, Arch, Manjaro, openSUSE, Ubuntu, Alpine)

For any Linux distribution (or for a local non-root user install after dependencies are present), run the universal installer script:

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
Search for **YT Music** in your Linux desktop environment's application launcher (GNOME, KDE Plasma, XFCE, Cinnamon, MATE, etc.).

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

| Component | `.deb` System Location | User (`install.sh`) Location | Size |
| :--- | :--- | :--- | :--- |
| `.deb` Installer Package | `ytm-desktop_1.0.0_all.deb` | — | **~16 KB** |
| Main Application | `/usr/lib/ytm-desktop/ytm_gui.py` | `~/.local/share/ytm-desktop/ytm_gui.py` | **~34 KB** |
| CLI Launchers | `/usr/bin/ytm-desktop`, `/usr/bin/yt-music` | `~/.local/bin/ytm-desktop`, `~/.local/bin/yt-music` | **~4 KB** |
| Desktop Entry | `/usr/share/applications/ytm-desktop.desktop` | `~/.local/share/applications/ytm-desktop.desktop` | **~4 KB** |
| Vector App Icon | `/usr/share/icons/hicolor/scalable/apps/ytm-desktop.svg` | `~/.local/share/icons/hicolor/scalable/apps/ytm-desktop.svg` | **~4 KB** |
| **Total Installed Footprint** | | | **~104 KB (~0.1 MB)** |

---

## 🗑️ Uninstallation (Terminal)

### 1. If Installed via `.deb` Package
Remove the package using `apt`:
```bash
sudo apt remove ytm-desktop
```
*(Or `sudo apt purge ytm-desktop` to remove configuration metadata as well.)*

### 2. If Installed via `./install.sh`
Run the uninstaller script from the project folder:
```bash
./uninstall.sh
```
To also delete your saved login cookies and browser cache:
```bash
./uninstall.sh --purge
```

### 3. Complete Removal One-Liner (From Anywhere in Terminal)
To remove both `.deb` and local installations along with all saved user cache and login data in one command:
```bash
sudo apt remove -y ytm-desktop 2>/dev/null; rm -rf ~/.local/bin/ytm-desktop ~/.local/bin/yt-music ~/.local/share/applications/ytm-desktop.desktop ~/.local/share/icons/hicolor/scalable/apps/ytm-desktop.svg ~/.local/share/ytm-desktop ~/.cache/ytm-desktop
```
