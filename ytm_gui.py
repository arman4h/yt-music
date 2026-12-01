#!/usr/bin/env python3
"""
YT Music — a lightweight Linux desktop window for https://music.youtube.com

It is a native browser tab in its own app window: YouTube's own web player, your own
login (kept between launches), nothing downloaded or re-streamed by this program.

Supports two backends out of the box:
  1. System WebKit2GTK (PyGObject / GTK3) — < 1 MB installed footprint (uses Linux system libraries)
  2. PySide6 / QtWebEngine — automatic fallback if PySide6 is installed

Usage:
    python3 ytm_gui.py
    python3 ytm_gui.py --install-desktop     # add an app-menu launcher
    python3 ytm_gui.py --uninstall-desktop   # remove the app-menu launcher
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

APP_ID = "ytm-desktop"
APP_NAME = "YT Music"
APP_VERSION = "1.0.0"
HOME_URL = "https://music.youtube.com"

# Links to anywhere else open in your normal browser instead of inside the app
INTERNAL_DOMAINS = (
    "youtube.com",
    "google.com",
    "gstatic.com",
    "googleusercontent.com",
    "googleapis.com",
    "ytimg.com",
    "ggpht.com",
)
BROWSERS = ["chrome", "chromium", "brave", "firefox", "edge", "vivaldi", "opera"]

ICON_SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 176 176" width="512" height="512">
  <circle cx="88" cy="88" r="88" fill="#FF0000"/>
  <path fill="#FFFFFF" d="M88,42c25.4,0,46,20.6,46,46s-20.6,46-46,46s-46-20.6-46-46S62.6,42,88,42 M88,36c-28.7,0-52,23.3-52,52s23.3,52,52,52s52-23.3,52-52S116.7,36,88,36L88,36z"/>
  <polygon fill="#FFFFFF" points="72,111 111,87 72,65"/>
</svg>
"""


def get_data_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    d = base / APP_ID
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    d = base / APP_ID
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_png_icon(target_path: Path, size: int = 256) -> bool:
    """Render ICON_SVG to a PNG file at the specified pixel dimensions using GdkPixbuf."""
    try:
        import gi

        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        target_path.parent.mkdir(parents=True, exist_ok=True)
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(size, size)
        loader.write(ICON_SVG.encode("utf-8"))
        loader.close()
        pixbuf = loader.get_pixbuf()
        if pixbuf:
            pixbuf.savev(str(target_path), "png", [], [])
            return True
    except Exception:
        pass
    return False


def ensure_icon() -> Path:
    for sys_candidate in (
        Path(f"/usr/share/icons/hicolor/256x256/apps/{APP_ID}.png"),
        Path(f"/usr/share/icons/hicolor/scalable/apps/{APP_ID}.svg"),
        Path(f"/usr/share/pixmaps/{APP_ID}.png"),
    ):
        if sys_candidate.exists():
            return sys_candidate

    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    svg_dir = data_home / "icons/hicolor/scalable/apps"
    svg_dir.mkdir(parents=True, exist_ok=True)
    svg_path = svg_dir / f"{APP_ID}.svg"
    svg_path.write_text(ICON_SVG, encoding="utf-8")

    for sz in (48, 64, 128, 256, 512):
        png_path = data_home / f"icons/hicolor/{sz}x{sz}/apps/{APP_ID}.png"
        if not png_path.exists():
            render_png_icon(png_path, sz)

    png_256 = data_home / f"icons/hicolor/256x256/apps/{APP_ID}.png"
    return png_256 if png_256.exists() else svg_path


def is_internal_host(host: str) -> bool:
    h = (host or "").lower()
    return any(h == d or h.endswith("." + d) for d in INTERNAL_DOMAINS)


def is_internal_url(url_str: str) -> bool:
    if not url_str or url_str.startswith(("about:", "javascript:", "data:", "blob:")):
        return True
    try:
        parsed = urlparse(url_str)
        return is_internal_host(parsed.hostname or "")
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Built-in Browser Cookie Importer (Zero heavy dependencies required)         #
# --------------------------------------------------------------------------- #
@dataclass
class CookieRecord:
    name: str
    value: str
    domain: str
    path: str
    secure: bool
    http_only: bool
    expires: int | None


def _get_libsecret_password(app_names: tuple[str, ...]) -> bytes:
    """Retrieve Chromium Safe Storage password from Linux keyring via GI Secret or secretstorage."""
    try:
        import gi

        gi.require_version("Secret", "1")
        from gi.repository import Secret

        service = Secret.Service.get_sync(Secret.ServiceFlags.LOAD_COLLECTIONS, None)
        if service:
            for col in service.get_collections():
                for item in col.get_items():
                    attrs = item.get_attributes() or {}
                    label = item.get_label() or ""
                    app = attrs.get("application", "").lower()
                    if app in app_names or any(a in label.lower() for a in app_names):
                        if "safe storage" in label.lower() and "control" not in label.lower():
                            item.load_secret_sync(None)
                            sec = item.get_secret()
                            if sec and sec.get_text():
                                return sec.get_text().encode("utf-8")
    except Exception:
        pass

    try:
        import secretstorage

        bus = secretstorage.dbus_init()
        for col in secretstorage.get_all_collections(bus):
            for item in col.get_all_items():
                attrs = item.get_attributes() or {}
                label = item.get_label() or ""
                app = attrs.get("application", "").lower()
                if app in app_names or any(a in label.lower() for a in app_names):
                    if "safe storage" in label.lower() and "control" not in label.lower():
                        return item.get_secret()
    except Exception:
        pass

    return b"peanuts"


def _decrypt_chromium_value(enc: bytes, key: bytes, db_version: int) -> str:
    if not enc or enc[:3] not in (b"v10", b"v11"):
        return ""
    payload = enc[3:]
    pt = b""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        cipher = Cipher(algorithms.AES(key), modes.CBC(b" " * 16))
        dec = cipher.decryptor()
        pt = dec.update(payload) + dec.finalize()
    except ImportError:
        try:
            from Crypto.Cipher import AES

            cipher = AES.new(key, AES.MODE_CBC, b" " * 16)
            pt = cipher.decrypt(payload)
        except ImportError:
            return ""
    except Exception:
        return ""

    if not pt:
        return ""
    pad = pt[-1]
    if isinstance(pad, int) and 1 <= pad <= 16:
        pt = pt[:-pad]
    if db_version >= 24 and len(pt) > 32:
        pt = pt[32:]
    return pt.decode("utf-8", errors="ignore")


def _extract_chromium_cookies(browser: str) -> list[CookieRecord]:
    home = Path.home()
    cfg = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    search_roots: dict[str, list[tuple[Path, tuple[str, ...]]]] = {
        "chrome": [
            (cfg / "google-chrome", ("chrome", "google-chrome")),
            (home / ".var/app/com.google.Chrome/config/google-chrome", ("chrome",)),
        ],
        "chromium": [
            (cfg / "chromium", ("chromium",)),
            (home / "snap/chromium/common/chromium", ("chromium",)),
            (home / ".var/app/org.chromium.Chromium/config/chromium", ("chromium",)),
        ],
        "brave": [
            (cfg / "BraveSoftware/Brave-Browser", ("brave",)),
            (home / ".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser", ("brave",)),
        ],
        "edge": [
            (cfg / "microsoft-edge", ("microsoft-edge", "edge", "chrome")),
        ],
        "vivaldi": [
            (cfg / "vivaldi", ("vivaldi", "chrome")),
        ],
        "opera": [
            (cfg / "opera", ("opera", "chrome")),
        ],
    }

    for root, keyring_apps in search_roots.get(browser, []):
        if not root.exists():
            continue
        candidates = [root / "Default/Cookies", root / "Default/Network/Cookies"]
        candidates.extend(sorted(root.glob("Profile */Cookies")))
        candidates.extend(sorted(root.glob("Profile */Network/Cookies")))
        for db_file in candidates:
            if not db_file.is_file():
                continue
            pw = _get_libsecret_password(keyring_apps)
            keys = [hashlib.pbkdf2_hmac("sha1", pw, b"saltysalt", 1, 16)]
            if pw != b"peanuts":
                keys.append(hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1, 16))

            for key in keys:
                cookies: list[CookieRecord] = []
                with tempfile.TemporaryDirectory() as tmpdir:
                    tmp_db = Path(tmpdir) / "Cookies"
                    shutil.copy2(db_file, tmp_db)
                    for suffix in ("-wal", "-shm"):
                        side = db_file.with_name(db_file.name + suffix)
                        if side.exists():
                            shutil.copy2(side, Path(tmpdir) / ("Cookies" + suffix))
                    try:
                        conn = sqlite3.connect(f"file:{tmp_db}?mode=ro", uri=True)
                        cur = conn.cursor()
                        ver_row = cur.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
                        db_ver = int(ver_row[0]) if ver_row else 0
                        rows = cur.execute(
                            "SELECT host_key, name, value, encrypted_value, path, expires_utc, is_secure, is_httponly "
                            "FROM cookies WHERE host_key LIKE '%youtube.com' OR host_key LIKE '%google.com'"
                        ).fetchall()
                        conn.close()
                    except Exception:
                        continue

                for host, name, val, enc, path, exp_utc, sec, http in rows:
                    if not val and enc:
                        val = _decrypt_chromium_value(bytes(enc), key, db_ver)
                    if not val:
                        continue
                    expires = None
                    if exp_utc:
                        unix_exp = int(exp_utc / 1_000_000) - 11644473600
                        if unix_exp > 0:
                            expires = unix_exp
                    cookies.append(
                        CookieRecord(
                            name=name,
                            value=val,
                            domain=host,
                            path=path or "/",
                            secure=bool(sec),
                            http_only=bool(http),
                            expires=expires,
                        )
                    )
                if any(c.name in ("__Secure-3PAPISID", "SAPISID", "SID") for c in cookies):
                    return cookies
    return []


def _extract_firefox_cookies() -> list[CookieRecord]:
    home = Path.home()
    roots = [
        home / ".mozilla/firefox",
        home / "snap/firefox/common/.mozilla/firefox",
        home / ".var/app/org.mozilla.firefox/.mozilla/firefox",
    ]
    for root in roots:
        if not root.exists():
            continue
        db_files: list[Path] = []
        ini_file = root / "profiles.ini"
        if ini_file.exists():
            cp = configparser.ConfigParser()
            try:
                cp.read(ini_file)
                for sec in cp.sections():
                    if cp.has_option(sec, "Path"):
                        p = cp.get(sec, "Path")
                        prof_dir = (root / p) if cp.get(sec, "IsRelative", fallback="1") == "1" else Path(p)
                        cand = prof_dir / "cookies.sqlite"
                        if cand.is_file():
                            db_files.append(cand)
            except Exception:
                pass
        for cand in root.glob("*/cookies.sqlite"):
            if cand not in db_files:
                db_files.append(cand)

        for db_file in db_files:
            cookies: list[CookieRecord] = []
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_db = Path(tmpdir) / "cookies.sqlite"
                shutil.copy2(db_file, tmp_db)
                for suffix in ("-wal", "-shm"):
                    side = db_file.with_name(db_file.name + suffix)
                    if side.exists():
                        shutil.copy2(side, Path(tmpdir) / ("cookies.sqlite" + suffix))
                try:
                    conn = sqlite3.connect(f"file:{tmp_db}?mode=ro", uri=True)
                    rows = conn.execute(
                        "SELECT host, name, value, path, expiry, isSecure, isHttpOnly "
                        "FROM moz_cookies WHERE host LIKE '%youtube.com' OR host LIKE '%google.com'"
                    ).fetchall()
                    conn.close()
                except Exception:
                    continue

            for host, name, val, path, exp, sec, http in rows:
                if not val:
                    continue
                cookies.append(
                    CookieRecord(
                        name=name,
                        value=val,
                        domain=host,
                        path=path or "/",
                        secure=bool(sec),
                        http_only=bool(http),
                        expires=int(exp) if exp else None,
                    )
                )
            if any(c.name in ("__Secure-3PAPISID", "SAPISID", "SID") for c in cookies):
                return cookies
    return []


def extract_browser_login() -> tuple[str | None, list[CookieRecord]]:
    """Try built-in lightweight extractor first, then fallback to yt_dlp if installed."""
    for name in BROWSERS:
        try:
            jar = _extract_firefox_cookies() if name == "firefox" else _extract_chromium_cookies(name)
            if any(c.name in ("__Secure-3PAPISID", "SAPISID") for c in jar):
                return name, jar
        except Exception:
            continue

    try:
        from yt_dlp.cookies import extract_cookies_from_browser

        for name in BROWSERS:
            try:
                raw_jar = list(extract_cookies_from_browser(name))
            except Exception:
                continue
            if any(c.name == "__Secure-3PAPISID" for c in raw_jar):
                jar = [
                    CookieRecord(
                        name=c.name,
                        value=c.value or "",
                        domain=c.domain or "",
                        path=c.path or "/",
                        secure=bool(c.secure),
                        http_only=bool(c.has_nonstandard_attr("HttpOnly")),
                        expires=int(c.expires) if c.expires else None,
                    )
                    for c in raw_jar
                    if (c.domain or "").lstrip(".").endswith(("youtube.com", "google.com"))
                ]
                return name, jar
    except ImportError:
        pass

    return None, []


# --------------------------------------------------------------------------- #
# Backend 1: Native Linux WebKit2GTK (PyGObject / GTK 3) — < 1 MB footprint   #
# --------------------------------------------------------------------------- #
def run_webkit_gtk() -> int:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("Soup", "3.0")
    gi.require_version("WebKit2", "4.1")
    from gi.repository import Gdk, Gio, GLib, Gtk, Soup, WebKit2

    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)

    data_dir = get_data_dir() / "webkit"
    cache_dir = get_cache_dir() / "webkit"
    data_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cookies_db = data_dir / "cookies.sqlite"

    class WebKitApp(Gtk.Window):
        def __init__(self):
            super().__init__(title=APP_NAME)
            self.set_default_size(1200, 800)
            self.set_wmclass(APP_ID, APP_NAME)

            icon_path = ensure_icon()
            if icon_path.exists():
                try:
                    self.set_icon_from_file(str(icon_path))
                except Exception:
                    self.set_icon_name("multimedia-player")

            self.data_manager = WebKit2.WebsiteDataManager(
                base_data_directory=str(data_dir),
                base_cache_directory=str(cache_dir),
            )
            self.web_context = WebKit2.WebContext.new_with_website_data_manager(self.data_manager)
            self.cookie_manager = self.web_context.get_cookie_manager()
            self.cookie_manager.set_persistent_storage(
                str(cookies_db), WebKit2.CookiePersistentStorage.SQLITE
            )
            self.cookie_manager.set_accept_policy(WebKit2.CookieAcceptPolicy.ALWAYS)

            settings = WebKit2.Settings()
            settings.set_media_playback_requires_user_gesture(False)
            settings.set_enable_mediasource(True)
            settings.set_enable_webaudio(True)
            # Disable WebRTC camera/microphone enumeration (prevents WebKit/GStreamer from probing /dev/video0)
            settings.set_enable_media_stream(False)
            settings.set_enable_mock_capture_devices(False)
            settings.set_enable_smooth_scrolling(True)
            settings.set_user_agent(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            )

            self.view = WebKit2.WebView.new_with_context(self.web_context)
            self.view.set_settings(settings)
            self.view.set_background_color(Gdk.RGBA(0.059, 0.059, 0.059, 1.0))

            self.view.connect("notify::title", self._on_title_changed)
            self.view.connect("decide-policy", self._on_decide_policy)
            self.view.connect("create", self._on_create_web_view)
            self.view.connect("permission-request", self._on_permission_request)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.add(vbox)

            menubar = Gtk.MenuBar()
            ytm_menu_item = Gtk.MenuItem(label=APP_NAME)
            ytm_menu = Gtk.Menu()
            ytm_menu_item.set_submenu(ytm_menu)
            menubar.append(ytm_menu_item)

            accel_group = Gtk.AccelGroup()
            self.add_accel_group(accel_group)

            menu_entries = [
                ("Reload", self.reload_page, "F5"),
                ("Import login from my browser…", self.import_login, None),
                ("Sign out and clear data", self.sign_out, None),
                ("Quit", lambda *_: self.close(), "<Control>q"),
            ]
            for text, callback, shortcut in menu_entries:
                item = Gtk.MenuItem(label=text)
                item.connect("activate", lambda _w, fn=callback: fn())
                if shortcut:
                    key, mod = Gtk.accelerator_parse(shortcut)
                    item.add_accelerator("activate", accel_group, key, mod, Gtk.AccelFlags.VISIBLE)
                ytm_menu.append(item)

            vbox.pack_start(menubar, False, False, 0)
            vbox.pack_start(self.view, True, True, 0)

            self.connect("key-press-event", self._on_key_press)
            self.connect("destroy", lambda *_: Gtk.main_quit())

            self.view.load_uri(HOME_URL)

        def _on_title_changed(self, view, _param):
            title = view.get_title()
            self.set_title(title if title else APP_NAME)

        def _on_decide_policy(self, _view, decision, decision_type):
            if decision_type in (
                WebKit2.PolicyDecisionType.NAVIGATION_ACTION,
                WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION,
            ):
                action = decision.get_navigation_action()
                req = action.get_request()
                uri = req.get_uri() if req else ""

                if decision_type == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
                    if is_internal_url(uri):
                        self.view.load_uri(uri)
                    else:
                        Gio.AppInfo.launch_default_for_uri(uri, None)
                    decision.ignore()
                    return True

                if (
                    action.get_navigation_type() == WebKit2.NavigationType.LINK_CLICKED
                    and decision.get_frame_name() in (None, "", "_self", "_top")
                    and not is_internal_url(uri)
                ):
                    Gio.AppInfo.launch_default_for_uri(uri, None)
                    decision.ignore()
                    return True
            return False

        def _on_create_web_view(self, _view, navigation_action):
            req = navigation_action.get_request()
            uri = req.get_uri() if req else ""
            if uri and uri != "about:blank":
                if is_internal_url(uri):
                    self.view.load_uri(uri)
                else:
                    Gio.AppInfo.launch_default_for_uri(uri, None)
            return None

        def _on_permission_request(self, _view, request):
            # Explicitly deny camera/microphone/device-info permission requests
            if isinstance(
                request,
                (
                    WebKit2.UserMediaPermissionRequest,
                    WebKit2.DeviceInfoPermissionRequest,
                ),
            ):
                request.deny()
                return True
            return False

        def _on_key_press(self, _widget, event):
            ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
            keyname = Gdk.keyval_name(event.keyval)
            if keyname == "F5" or (ctrl and keyname in ("r", "R")):
                self.reload_page()
                return True
            if ctrl and keyname in ("plus", "equal", "KP_Add"):
                self._zoom(0.1)
                return True
            if ctrl and keyname in ("minus", "underscore", "KP_Subtract"):
                self._zoom(-0.1)
                return True
            if ctrl and keyname in ("0", "KP_0"):
                self.view.set_zoom_level(1.0)
                return True
            return False

        def _zoom(self, delta: float):
            z = self.view.get_zoom_level()
            self.view.set_zoom_level(max(0.4, min(3.0, round(z + delta, 2))))

        def reload_page(self):
            self.view.reload()

        def sign_out(self):
            def _on_cleared(mgr, res):
                try:
                    mgr.clear_finish(res)
                except Exception:
                    pass
                self.view.load_uri(HOME_URL)

            self.data_manager.clear(WebKit2.WebsiteDataTypes.ALL, 0, None, _on_cleared)

        def import_login(self):
            browser_name, jar = extract_browser_login()
            if not browser_name or not jar:
                self._show_message(
                    "No logged-in YouTube session found.\n\n"
                    "Log in to music.youtube.com in your browser (Chrome, Chromium, Brave, or Firefox) first."
                )
                return

            now = int(time.time())
            pending = [0]

            def _on_cookie_added(mgr, res):
                try:
                    mgr.add_cookie_finish(res)
                except Exception:
                    pass
                pending[0] -= 1
                if pending[0] <= 0:
                    GLib.timeout_add(600, lambda: (self.view.reload(), False)[1])

            for c in jar:
                d = c.domain or ""
                if not d.lstrip(".").endswith(("youtube.com", "google.com")):
                    continue
                max_age = max(60, c.expires - now) if c.expires else -1
                domain = d if d.startswith(".") else d.lstrip(".")
                sc = Soup.Cookie.new(c.name, c.value, domain, c.path or "/", max_age)
                sc.set_secure(bool(c.secure))
                sc.set_http_only(bool(c.http_only))
                pending[0] += 1
                self.cookie_manager.add_cookie(sc, None, _on_cookie_added)

            self._show_message(f"Imported your login from {browser_name}.")

        def _show_message(self, text: str):
            dlg = Gtk.MessageDialog(
                transient_for=self,
                flags=0,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK,
                text=APP_NAME,
            )
            dlg.format_secondary_text(text)
            dlg.run()
            dlg.destroy()

    win = WebKitApp()
    win.show_all()
    Gtk.main()
    return 0


# --------------------------------------------------------------------------- #
# Backend 2: PySide6 / QtWebEngine                                            #
# --------------------------------------------------------------------------- #
def run_pyside6() -> int:
    os.environ.setdefault(
        "QTWEBENGINE_CHROMIUM_FLAGS", "--enable-features=HardwareMediaKeyHandling,MediaSessionService"
    )

    from PySide6.QtCore import QCoreApplication, QDateTime, QEvent, Qt, QTimer, QUrl
    from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QKeySequence, QShortcut
    from PySide6.QtNetwork import QNetworkCookie
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

    def internal(url: QUrl) -> bool:
        return is_internal_host(url.host())

    class Page(QWebEnginePage):
        def acceptNavigationRequest(self, url, nav_type, is_main_frame):
            clicked = nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked
            if is_main_frame and clicked and not internal(url):
                QDesktopServices.openUrl(url)
                return False
            return super().acceptNavigationRequest(url, nav_type, is_main_frame)

        def createWindow(self, _type):
            tmp = Page(self.profile(), self)
            tmp.urlChanged.connect(lambda u: self._popup(u, tmp))
            return tmp

        def _popup(self, url, tmp):
            if url.isEmpty() or url.toString() == "about:blank":
                return
            if internal(url):
                self.load(url)
            else:
                QDesktopServices.openUrl(url)
            tmp.deleteLater()

    class App(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(APP_NAME)
            self.resize(1200, 800)

            icon_path = ensure_icon()
            if icon_path.exists():
                self.setWindowIcon(QIcon(str(icon_path)))

            self.profile = QWebEngineProfile(APP_ID, self)
            self.profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
            )
            self.profile.setHttpUserAgent(
                re.sub(r" QtWebEngine/\S+", "", self.profile.httpUserAgent())
            )
            self.profile.settings().setAttribute(
                QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False
            )

            self.page = Page(self.profile, self)
            self.page.setBackgroundColor(QColor("#0f0f0f"))
            self.page.featurePermissionRequested.connect(
                lambda url, feat: self.page.setFeaturePermission(
                    url, feat, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
                )
            )
            self.view = QWebEngineView(self)
            self.view.setPage(self.page)
            self.setCentralWidget(self.view)
            self.page.titleChanged.connect(self.setWindowTitle)
            self.view.iconChanged.connect(self.setWindowIcon)

            menu = self.menuBar().addMenu(APP_NAME)
            for text, fn, key in (
                ("Reload", self.view.reload, "F5"),
                ("Import login from my browser…", self.import_login, None),
                ("Sign out and clear data", self.sign_out, None),
                ("Quit", self.close, "Ctrl+Q"),
            ):
                act = QAction(text, self)
                if key:
                    act.setShortcut(key)
                act.triggered.connect(fn)
                menu.addAction(act)

            zoom = lambda d: self.view.setZoomFactor(max(0.4, min(3.0, self.view.zoomFactor() + d)))  # noqa: E731
            QShortcut(QKeySequence.StandardKey.ZoomIn, self, activated=lambda: zoom(0.1))
            QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: zoom(0.1))
            QShortcut(QKeySequence.StandardKey.ZoomOut, self, activated=lambda: zoom(-0.1))
            QShortcut(QKeySequence("Ctrl+0"), self, activated=lambda: self.view.setZoomFactor(1.0))

            self.view.load(QUrl(HOME_URL))

        def closeEvent(self, event):
            self.view.setPage(None)
            self.page.deleteLater()
            super().closeEvent(event)

        def sign_out(self):
            self.profile.cookieStore().deleteAllCookies()
            self.profile.clearHttpCache()
            self.view.load(QUrl(HOME_URL))

        def import_login(self):
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                browser_name, jar = extract_browser_login()
                if browser_name and jar:
                    self._inject(jar)
                    QTimer.singleShot(1200, self.view.reload)
                    msg = f"Imported your login from {browser_name}."
                else:
                    msg = "No logged-in YouTube session found. Log in to music.youtube.com in your browser first."
            finally:
                QApplication.restoreOverrideCursor()
            QMessageBox.information(self, APP_NAME, msg)

        def _inject(self, jar: list[CookieRecord]):
            store = self.profile.cookieStore()
            for c in jar:
                d = c.domain or ""
                if not d.lstrip(".").endswith(("youtube.com", "google.com")):
                    continue
                qc = QNetworkCookie(c.name.encode(), (c.value or "").encode())
                if d.startswith("."):
                    qc.setDomain(d)
                qc.setPath(c.path or "/")
                qc.setSecure(bool(c.secure))
                if c.http_only:
                    qc.setHttpOnly(True)
                if c.expires:
                    qc.setExpirationDate(QDateTime.fromSecsSinceEpoch(int(c.expires)))
                store.setCookie(qc, QUrl("https://" + d.lstrip(".")))

    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setDesktopFileName(APP_ID)
    win = App()
    win.show()
    code = app.exec()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return code


# --------------------------------------------------------------------------- #
# Desktop Integration & CLI Entrypoint                                        #
# --------------------------------------------------------------------------- #
def install_desktop(exec_target: str | None = None):
    icon_path = ensure_icon()
    desktop_dir = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications"
    desktop_dir.mkdir(parents=True, exist_ok=True)
    desktop_file = desktop_dir / f"{APP_ID}.desktop"

    if not exec_target:
        installed_bin = Path.home() / ".local/bin" / APP_ID
        if installed_bin.exists():
            exec_target = str(installed_bin)
        else:
            exec_target = f"{sys.executable} {Path(__file__).resolve()}"

    desktop_file.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "GenericName=Music Player\n"
        "Comment=YouTube Music Desktop Player\n"
        f"Exec={exec_target}\n"
        f"Icon={icon_path}\n"
        "Categories=AudioVideo;Audio;Player;Music;\n"
        "Keywords=YouTube;Music;Streaming;Audio;Player;\n"
        "Terminal=false\n"
        f"StartupWMClass={APP_ID}\n"
        "StartupNotify=true\n",
        encoding="utf-8",
    )
    print(f"Installed launcher: {desktop_file}")
    print(f"Installed icon:     {icon_path}")


def uninstall_desktop():
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    targets = [
        data_home / "applications" / f"{APP_ID}.desktop",
        data_home / "icons/hicolor/scalable/apps" / f"{APP_ID}.svg",
    ]
    for sz in (48, 64, 128, 256, 512):
        targets.append(data_home / f"icons/hicolor/{sz}x{sz}/apps/{APP_ID}.png")
    for t in targets:
        if t.exists():
            t.unlink()
            print(f"Removed: {t}")


def has_webkit_gtk() -> bool:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Soup", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gtk, Soup, WebKit2  # noqa: F401

        return True
    except Exception:
        return False


def has_pyside6() -> bool:
    try:
        import PySide6.QtWebEngineWidgets  # noqa: F401

        return True
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description=f"{APP_NAME} — Linux Desktop Player")
    parser.add_argument(
        "--install-desktop",
        action="store_true",
        help="Install desktop launcher and application icon",
    )
    parser.add_argument(
        "--uninstall-desktop",
        action="store_true",
        help="Remove desktop launcher and application icon",
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "webkit", "qt"],
        default=os.environ.get("YTM_BACKEND", "auto"),
        help="Choose web engine backend (default: auto)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify available backends and exit",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} {APP_VERSION}",
    )
    args, _unknown = parser.parse_known_args()

    if args.install_desktop:
        install_desktop()
        return
    if args.uninstall_desktop:
        uninstall_desktop()
        return

    wk_ok = has_webkit_gtk()
    qt_ok = has_pyside6()

    if args.check:
        print(f"WebKit2GTK backend available: {wk_ok}")
        print(f"PySide6 QtWebEngine available: {qt_ok}")
        sys.exit(0 if (wk_ok or qt_ok) else 1)

    if args.backend == "webkit" or (args.backend == "auto" and wk_ok):
        if not wk_ok:
            sys.exit("Error: WebKit2GTK backend requested, but gir1.2-webkit2-4.1 is not installed.")
        sys.exit(run_webkit_gtk())

    if args.backend == "qt" or (args.backend == "auto" and qt_ok):
        if not qt_ok:
            sys.exit("Error: Qt backend requested, but PySide6 is not installed.")
        sys.exit(run_pyside6())

    sys.exit(
        "Error: No supported web backend found.\n"
        "Run ./install.sh to automatically install the lightweight system WebKit2GTK dependencies (< 5 MB)."
    )


if __name__ == "__main__":
    main()
