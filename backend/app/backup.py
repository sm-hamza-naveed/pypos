"""Automatic daily database backups (+ on demand from the Settings page)."""
from __future__ import annotations

import logging
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .config import settings

log = logging.getLogger("pos.backup")
BACKUP_DIR = settings.data_dir / "backups"
KEEP = 30
_lock = threading.Lock()


def db_path() -> Optional[Path]:
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        return None
    return Path(url[len("sqlite:///"):])


def make_backup(tag: str = "manual") -> Path:
    src = db_path()
    if src is None or not src.exists():
        raise RuntimeError("Backups are only available for the built-in SQLite database")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dest = BACKUP_DIR / f"pos-{datetime.now():%Y%m%d-%H%M%S}-{tag}.db"
    with _lock:
        # SQLite online backup: consistent copy while the shop keeps selling.
        with sqlite3.connect(src) as s, sqlite3.connect(dest) as d:
            s.backup(d)
        d.close()
        s.close()
        for old in list_backups()[KEEP:]:
            (BACKUP_DIR / old["name"]).unlink(missing_ok=True)
    log.info("Backup written: %s", dest)
    return dest


def list_backups() -> List[dict]:
    if not BACKUP_DIR.exists():
        return []
    files = sorted(BACKUP_DIR.glob("pos-*.db"), key=lambda p: p.name, reverse=True)
    return [
        {"name": f.name, "size": f.stat().st_size, "created_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")}
        for f in files
    ]


def _daily_loop() -> None:
    while True:
        try:
            today = f"pos-{datetime.now():%Y%m%d}-"
            if not any(b["name"].startswith(today) for b in list_backups()):
                make_backup("auto")
        except Exception:  # never let backups crash the server
            log.exception("Automatic backup failed")
        time.sleep(3600)


def start_daily_backups() -> None:
    if db_path() is not None:
        threading.Thread(target=_daily_loop, name="pos-backup", daemon=True).start()
