"""PyPOS desktop app: a native window (pywebview / Edge WebView2) around the React UI.

* Installed with PyPOS-Setup.exe -> the PyPOS Windows service runs the server; this
  window just connects to it (waiting a little while the service starts up).
* No service installed (developer / single PC without installer) -> an embedded
  server is started in the background ("standalone mode").
* If the WebView2 runtime is missing, the UI opens in the default web browser instead.

Usage:
    PyPOS.exe                                   # connect to this PC
    PyPOS.exe --url http://192.168.1.10:8765    # a till connecting to the server PC
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SERVICE_NAME = "PyPOS"


def is_up(url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def service_state() -> str | None:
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


def show(url: str | None, html: str | None = None) -> None:
    icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "pypos.ico")
    try:
        import webview  # pywebview

        webview.create_window("PyPOS", url=url, html=html, width=1366, height=820, min_size=(1024, 680),
                              confirm_close=bool(url))
        try:
            webview.start(icon=icon if os.path.exists(icon) else None)
        except TypeError:  # older pywebview without the icon argument
            webview.start()
    except Exception:
        # e.g. WebView2 runtime missing: fall back to the default browser
        if url:
            webbrowser.open(url)
            if getattr(sys, "frozen", False) is False:
                input("PyPOS opened in your browser. Press Enter to quit… ")
            else:
                time.sleep(5)


def main() -> None:
    from app.config import settings

    parser = argparse.ArgumentParser(description="PyPOS desktop")
    parser.add_argument("--url", default=os.environ.get("POS_SERVER_URL", f"http://127.0.0.1:{settings.port}"))
    args = parser.parse_args()
    url = args.url
    remote = not any(h in url for h in ("127.0.0.1", "localhost"))

    embedded = None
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
            embedded, _ = pos_server.run_in_thread(host="127.0.0.1")
            url = f"http://127.0.0.1:{settings.port}"
            wait_until_up(url, 15)

    show(url)
    if embedded is not None:
        embedded.should_exit = True


if __name__ == "__main__":
    main()
