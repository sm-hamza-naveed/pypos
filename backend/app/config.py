"""Application settings.

Values come from environment variables (prefix POS_) or a ``pos.ini``-style
``config.env`` file in the data directory. Defaults are sensible for a single
shop running the server on the same PC as the till.
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path
from typing import Optional


def _default_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
        return Path(base) / "PyPOS"
    return Path.home() / ".pypos"


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


DATA_DIR = Path(os.environ.get("POS_DATA_DIR", _default_data_dir()))
DATA_DIR.mkdir(parents=True, exist_ok=True)
_load_env_file(DATA_DIR / "config.env")


def _secret_key() -> str:
    if os.environ.get("POS_SECRET_KEY"):
        return os.environ["POS_SECRET_KEY"]
    key_file = DATA_DIR / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


class Settings:
    data_dir: Path = DATA_DIR
    database_url: str = os.environ.get(
        "POS_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'pos.db').as_posix()}"
    )
    host: str = os.environ.get("POS_HOST", "127.0.0.1")
    port: int = int(os.environ.get("POS_PORT", "8765"))
    secret_key: str = _secret_key()
    token_hours: int = int(os.environ.get("POS_TOKEN_HOURS", "12"))
    log_file: Path = DATA_DIR / "pos-server.log"


settings = Settings()


def frontend_dist() -> Optional[Path]:
    """Locate the built React app (works from source and from a PyInstaller bundle)."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "frontend_dist")
        candidates.append(Path(sys.executable).parent / "frontend_dist")
    here = Path(__file__).resolve().parent
    candidates.append(here.parent / "frontend_dist")
    candidates.append(here.parent.parent / "frontend" / "dist")
    for c in candidates:
        if (c / "index.html").exists():
            return c
    return None
