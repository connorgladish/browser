#!/usr/bin/env python3
"""
CJ Gladish
11/06/2025
Mr. Hazlewood
Simple Web Browser Project
"Miro Browser"

"""
import os
import sys
import time

def get_base_path():
    
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.dirname(os.path.abspath(__file__))

_chromium_flags = "--disable-gpu --disable-gpu-compositing --disable-software-rasterizer"

if os.environ.get("WEBENGINE_VERBOSE"):
    base = get_base_path()
    log_dir = os.path.join(base, "logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
    except Exception:
        pass

    timestamp = time.strftime("%Y%m%d-%H%M%S")
    log_path = os.path.join(log_dir, f"chromium-{timestamp}.log")

    try:
        logf = open(log_path, "a", buffering=1, encoding="utf-8", errors="backslashreplace")

        sys.stdout = logf
        sys.stderr = logf

        try:
            os.dup2(logf.fileno(), 1)  # stdout
            os.dup2(logf.fileno(), 2)  # stderr
        except Exception:
            # dup2 may fail
            pass

        _chromium_flags += f" --enable-logging=1 --v=1 --log-file=\"{log_path}\""
        if os.environ.get("WEBENGINE_REMOTE_DEBUGGING"):
            os.environ.setdefault("QTWEBENGINE_REMOTE_DEBUGGING", os.environ.get("WEBENGINE_REMOTE_DEBUGGING"))
        print(f"[DEBUG] Chromium logging enabled, writing to {log_path}")
    except Exception as e:
        try:
            print("[WARN] Could not open chromium log file, continuing without verbose logging:", e)
        except Exception:
            pass

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", _chromium_flags)

import threading
import socket
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

if sys.platform == "win32":
    try:
        import ctypes
        MY_APPID = u"com.cjgladish.miro"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(MY_APPID)
    except Exception:
        pass

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QToolBar,
    QAction,
    QLineEdit,
    QStatusBar,
    QMessageBox,
)
from PyQt5.QtWebEngineWidgets import QWebEngineView

HOME_URL = "https://www.google.com"


def find_icon_file():
    here = get_base_path()
    for fname in ("miro.ico", "miro.png", "icon.ico", "icon.png"):
        p = os.path.join(here, fname)
        if os.path.exists(p):
            return p
    return None


def find_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    addr, port = s.getsockname()
    s.close()
    return port


class SilentHTTPRequestHandler(SimpleHTTPRequestHandler):
    # silence the request logging to console
    def log_message(self, format, *args):
        pass


def start_local_server_if_present():
    
    base = get_base_path()
    www_dir = os.path.join(base, "www")
    index_file = os.path.join(www_dir, "index.html")
    if not os.path.isdir(www_dir) or not os.path.exists(index_file):
        return None

    port = find_free_port()
    handler_class = SilentHTTPRequestHandler
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), handler_class)
    except Exception:
        return None

    def server_thread():
        try:
            os.chdir(www_dir)
            server.serve_forever()
        except Exception:
            pass

    t = threading.Thread(target=server_thread, daemon=True)
    t.start()

    return f"http://127.0.0.1:{port}/index.html"


class miroBrowser(QMainWindow):
    def __init__(self, icon_path=None):
        super().__init__()
        self.setWindowTitle("miroBrowser")
        self.resize(1024, 768)

        if icon_path:
            try:
                self.setWindowIcon(QIcon(icon_path))
            except Exception:
                pass

        # view that is seen on the web
        self.view = QWebEngineView()
        self.setCentralWidget(self.view)

        # load home page (we will set HOME_URL before creating the browser)
        self.view.load(QUrl.fromUserInput(HOME_URL))

        # top toolbar
        navtb = QToolBar("Navigation")
        self.addToolBar(navtb)

        back_btn = QAction("Back", self)
        back_btn.setStatusTip("Go back")
        back_btn.triggered.connect(self.view.back)
        navtb.addAction(back_btn)

        forward_btn = QAction("Forward", self)
        forward_btn.setStatusTip("Go forward")
        forward_btn.triggered.connect(self.view.forward)
        navtb.addAction(forward_btn)

        reload_btn = QAction("Reload", self)
        reload_btn.setStatusTip("Reload page")
        reload_btn.triggered.connect(self.view.reload)
        navtb.addAction(reload_btn)

        home_btn = QAction("Home", self)
        home_btn.setStatusTip("Go home")
        home_btn.triggered.connect(self.navigate_home)
        navtb.addAction(home_btn)

        navtb.addSeparator()

        # address bar
        self.urlbar = QLineEdit()
        self.urlbar.returnPressed.connect(self.navigate_to_url)
        navtb.addWidget(self.urlbar)

        go_btn = QAction("Go", self)
        go_btn.setStatusTip("Load URL")
        go_btn.triggered.connect(self.navigate_to_url)
        navtb.addAction(go_btn)

        # status bar
        self.status = QStatusBar()
        self.setStatusBar(self.status)

        # signals
        self.view.urlChanged.connect(self.update_urlbar)
        self.view.loadStarted.connect(lambda: self.status.showMessage("Loading..."))
        self.view.loadProgress.connect(lambda p: self.status.showMessage(f"Loading... {p}%"))
        self.view.loadFinished.connect(self.on_load_finished)

    def navigate_home(self):
        self.view.load(QUrl.fromUserInput(HOME_URL))

    def navigate_to_url(self):
        text = self.urlbar.text().strip()
        if not text:
            return
        q = QUrl.fromUserInput(text)
        # keep a debug print but it will go to log file when WEBENGINE_VERBOSE is set
        print(f"[DEBUG] navigate_to_url -> {q.toString()}")
        if q.isValid():
            self.view.load(q)
        else:
            QMessageBox.warning(self, "Invalid URL", f"Cannot load URL: {text}")

    def on_load_finished(self, ok: bool):
        url = self.view.url().toString()
        print(f"[DEBUG] loadFinished: ok={ok}, url={url}")
        if not ok:
            def _print_html(html):
                print("[DEBUG] Page HTML:")
                print(html[:1000].replace("\n", "\\n"))
            try:
                self.view.page().toHtml(_print_html)
            except Exception:
                print("[DEBUG] toHtml() failed")
        else:
            self.status.showMessage("Done", 2000)
            print(f"[DEBUG] title: {self.view.title()}")

    def update_urlbar(self, q: QUrl):
        self.urlbar.setText(q.toDisplayString())
        self.urlbar.setCursorPosition(0)
        self.setWindowTitle(self.view.title() or "Miro")


def main():
    global HOME_URL

    local = start_local_server_if_present()
    if local:
        HOME_URL = local
        print(f"[INFO] Serving local home page at {HOME_URL}")
    else:
        print("[INFO] No local site found; using default HOME_URL")

    icon_path = find_icon_file()
    app = QApplication(sys.argv)

    # set global app icon 
    if icon_path:
        try:
            app.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass

    browser = miroBrowser(icon_path=icon_path)
    browser.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()