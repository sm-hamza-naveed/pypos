"""Run the POS HTTP server (API + React UI).

    python server.py                # foreground, uses POS_HOST / POS_PORT
    python server.py --host 0.0.0.0 # allow other tills on the LAN to connect

This module is also used by windows_service.py and desktop.py.
"""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import sys
import threading
from typing import Optional, Tuple

import uvicorn


def setup_logging() -> None:
    from app.config import settings

    handler = logging.handlers.RotatingFileHandler(settings.log_file, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr is not None:  # no console when running as a service / windowed exe
        root.addHandler(logging.StreamHandler())


def build_server(host: Optional[str] = None, port: Optional[int] = None) -> uvicorn.Server:
    from app.config import settings
    from app.main import app

    config = uvicorn.Config(
        app,
        host=host or settings.host,
        port=port or settings.port,
        log_config=None,  # use our logging setup
        access_log=False,
    )
    return uvicorn.Server(config)


def run_in_thread(host: Optional[str] = None, port: Optional[int] = None) -> Tuple[uvicorn.Server, threading.Thread]:
    server = build_server(host, port)
    server.install_signal_handlers = lambda: None  # signals only work on the main thread
    t = threading.Thread(target=server.run, name="pos-server", daemon=True)
    t.start()
    return server, t


def main() -> None:
    parser = argparse.ArgumentParser(description="PyPOS server")
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    setup_logging()
    build_server(args.host, args.port).run()


if __name__ == "__main__":
    main()
