"""PyPOS desktop app: a native window (pywebview / Edge WebView2) around the React UI.

* Installed with PyPOS-Setup.exe -> the PyPOS Windows service runs the server; this
  window just connects to it (waiting a little while the service starts up).
* No service installed (developer / single PC without installer) -> an embedded
  server is started in the background ("standalone mode").
* Windows 7 / 8 (no WebView2 there), pywebview not installed (the Windows 7 build) or the
  WebView2 runtime missing -> the UI opens in Chrome/Edge "app mode" (a window without tabs or
  address bar), or in the default web browser if neither is installed.

Usage:
    PyPOS.exe                                   # connect to this PC
    PyPOS.exe --url http://192.168.1.10:8765    # a till connecting to the server PC
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SERVICE_NAME = "PyPOS"


def is_up(url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def service_state() -> Optional[str]:
    """'RUNNING', 'STOPPED', 'START_PENDING', ... or None if the service is not installed."""
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(
            ["sc", "query", SERVICE_NAME], capture_output=True, text=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except Exception:
        return None
    for line in out.splitlines():
        if "STATE" in line:
            return line.split()[-1]
    return None


def wait_until_up(url: str, seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if is_up(url, 1):
            return True
        time.sleep(0.5)
    return False


ERROR_PAGE = """<html><body style="font-family:Segoe UI,sans-serif;padding:40px;color:#1d2433">
<h2>PyPOS can't reach its server</h2>
<p>The <b>PyPOS</b> background service on this computer is not running.</p>
<ol><li>Restart the computer, then open PyPOS again.</li>
<li>If that doesn't help, run the PyPOS installer again (choose <i>Repair / reinstall</i> – your data is kept).</li></ol>
<p style="color:#6b7486">Technical details: service state = {state}, address = {url}</p></body></html>"""


def native_window_supported() -> bool:
    """Edge WebView2 (what pywebview uses on Windows) needs Windows 10 or newer."""
    if sys.platform == "win32" and sys.getwindowsversion().major < 10:
        return False  # on Windows 7/8 pywebview would fall back to Internet Explorer, which can't run the UI
    try:
        import webview  # noqa: F401  (pywebview; not installed in the Windows 7 build)
    except ImportError:
        return False
    return True


def find_chromium() -> Optional[str]:
    """Chrome or Edge, which can show a page as an app window (no tabs / address bar)."""
    roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    rel = [r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"]
    for r in rel:
        for root in filter(None, roots):
            path = os.path.join(root, r)
            if os.path.isfile(path):
                return path
    return None


def open_in_browser(url: str) -> None:
    browser = find_chromium()
    if browser:
        try:
            subprocess.Popen([browser, f"--app={url}", "--window-size=1366,820"])
            return
        except OSError:
            pass
    webbrowser.open(url)


def show(url: Optional[str], html: Optional[str] = None) -> bool:
    """Show the UI (or an error page). Returns True if a native window was shown (and has been closed),
    False if the page was handed to a web browser (this call does not wait for it)."""
    if native_window_supported():
        icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "pypos.ico")
        try:
            import webview  # pywebview

            webview.create_window("PyPOS", url=url, html=html, width=1366, height=820, min_size=(1024, 680),
                                  confirm_close=bool(url))
            try:
                webview.start(icon=icon if os.path.exists(icon) else None)
            except TypeError:  # older pywebview without the icon argument
                webview.start()
            return True
        except Exception:
            pass  # e.g. WebView2 runtime missing: use a browser below

    if url is None:  # error page
        fd, path = tempfile.mkstemp(prefix="pypos-", suffix=".html")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(html or "")
        url = "file:///" + path.replace("\\", "/")
    open_in_browser(url)
    return False


def main() -> None:
    from app.config import settings

    parser = argparse.ArgumentParser(description="PyPOS desktop")
    parser.add_argument("--url", default=os.environ.get("POS_SERVER_URL", f"http://127.0.0.1:{settings.port}"))
    args = parser.parse_args()
    url = args.url
    remote = not any(h in url for h in ("127.0.0.1", "localhost"))

    embedded = thread = None
    if not is_up(url):
        state = None if remote else service_state()
        if remote or state is not None:
            # Server is a service (here or on another PC): give it time to start, never start a second one.
            if not wait_until_up(url, 45):
                show(None, ERROR_PAGE.format(state=state or "remote server", url=url))
                return
        else:
            import server as pos_server

            pos_server.setup_logging()
            embedded, thread = pos_server.run_in_thread(host="127.0.0.1")
            url = f"http://127.0.0.1:{settings.port}"
            wait_until_up(url, 15)

    native = show(url)
    if embedded is not None:
        if not native:
            # The UI is in a browser, which needs this process's embedded server: keep serving.
            if sys.stdin is not None and sys.stdin.isatty():
                input("PyPOS is running in your browser. Press Enter to stop the server… ")
            elif thread is not None:
                thread.join()
        embedded.should_exit = True


if __name__ == "__main__":
    main()
