#!/usr/bin/env python3
"""
YT Music — a plain desktop window for https://music.youtube.com

It is just a browser tab in its own app window: YouTube's own web player, your own
login (kept between launches), nothing downloaded or re-streamed by this program.

    pip install PySide6
    python3 ytm_app.py
    python3 ytm_app.py --install-desktop     # add an app-menu launcher
"""
import os
import re
import sys
from pathlib import Path

# Media keys / desktop media controls (ignored by Chromium builds that don't support it)
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS", "--enable-features=HardwareMediaKeyHandling,MediaSessionService"
)

from PySide6.QtCore import QCoreApplication, QDateTime, QEvent, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QAction, QColor, QDesktopServices, QKeySequence, QShortcut  # noqa: E402
from PySide6.QtNetwork import QNetworkCookie  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox  # noqa: E402

HOME = "https://music.youtube.com"
# Links to anywhere else open in your normal browser instead of inside the app
INTERNAL = ("youtube.com", "google.com", "gstatic.com", "googleusercontent.com",
            "googleapis.com", "ytimg.com", "ggpht.com")
BROWSERS = ["firefox", "chrome", "chromium", "brave", "edge", "vivaldi", "opera"]


def internal(url: QUrl) -> bool:
    h = url.host()
    return any(h == d or h.endswith("." + d) for d in INTERNAL)


class Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        clicked = nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked
        if is_main_frame and clicked and not internal(url):
            QDesktopServices.openUrl(url)
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    def createWindow(self, _type):
        # target=_blank / window.open: route to this tab (or the system browser if external)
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
        self.setWindowTitle("YT Music")
        self.resize(1200, 800)

        # A *named* profile is persistent: cookies and settings survive restarts.
        self.profile = QWebEngineProfile("ytm-desktop", self)
        self.profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        # Look like regular Chrome (drop the "QtWebEngine/x.y" token); helps Google sign-in
        self.profile.setHttpUserAgent(re.sub(r" QtWebEngine/\S+", "", self.profile.httpUserAgent()))
        self.profile.settings().setAttribute(
            QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)

        self.page = Page(self.profile, self)
        self.page.setBackgroundColor(QColor("#0f0f0f"))
        self.view = QWebEngineView(self)
        self.view.setPage(self.page)
        self.setCentralWidget(self.view)
        self.page.titleChanged.connect(self.setWindowTitle)
        self.view.iconChanged.connect(self.setWindowIcon)

        # tiny menu
        menu = self.menuBar().addMenu("YT Music")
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

        self.view.load(QUrl(HOME))

    def closeEvent(self, event):
        # delete the page before its profile, so Qt shuts down cleanly
        self.view.setPage(None)
        self.page.deleteLater()
        super().closeEvent(event)

    # ---- account ------------------------------------------------------------ #
    def sign_out(self):
        self.profile.cookieStore().deleteAllCookies()
        self.profile.clearHttpCache()
        self.view.load(QUrl(HOME))

    def import_login(self):
        """Fallback if Google refuses sign-in inside an app window: reuse your browser's login."""
        try:
            from yt_dlp.cookies import extract_cookies_from_browser
        except ImportError:
            QMessageBox.information(
                self, "YT Music", "This needs yt-dlp's cookie reader:\n\npip install yt-dlp secretstorage")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        msg = "No logged-in YouTube session found. Log in to music.youtube.com in your browser first."
        try:
            for name in BROWSERS:
                try:
                    jar = list(extract_cookies_from_browser(name))
                except Exception:  # noqa: BLE001  (browser not installed / unreadable)
                    continue
                if any(c.name == "__Secure-3PAPISID" for c in jar):
                    self._inject(jar)
                    QTimer.singleShot(1200, self.view.reload)
                    msg = f"Imported your login from {name}."
                    break
        finally:
            QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "YT Music", msg)

    def _inject(self, jar):
        store = self.profile.cookieStore()
        for c in jar:
            d = c.domain or ""
            if not d.lstrip(".").endswith(("youtube.com", "google.com")):
                continue
            qc = QNetworkCookie(c.name.encode(), (c.value or "").encode())
            if d.startswith("."):  # host-only cookies (e.g. __Host-*) must not carry a Domain
                qc.setDomain(d)
            qc.setPath(c.path or "/")
            qc.setSecure(bool(c.secure))
            if c.has_nonstandard_attr("HttpOnly"):
                qc.setHttpOnly(True)
            if c.expires:
                qc.setExpirationDate(QDateTime.fromSecsSinceEpoch(int(c.expires)))
            store.setCookie(qc, QUrl("https://" + d.lstrip(".")))


def install_desktop():
    path = Path.home() / ".local/share/applications/ytm-desktop.desktop"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\nType=Application\nName=YT Music\nComment=YouTube Music\n"
        f"Exec={sys.executable} {Path(__file__).resolve()}\nIcon=multimedia-player\n"
        "Categories=AudioVideo;Audio;Player;\nTerminal=false\nStartupWMClass=ytm-desktop\n"
    )
    print(f"Installed launcher: {path}")


def main():
    if "--install-desktop" in sys.argv:
        return install_desktop()
    app = QApplication(sys.argv)
    app.setApplicationName("ytm-desktop")
    app.setDesktopFileName("ytm-desktop")
    win = App()
    win.show()
    code = app.exec()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    sys.exit(code)


if __name__ == "__main__":
    main()
