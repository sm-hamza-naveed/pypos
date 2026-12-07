"""Shop settings stored in the database so an admin can change them from the UI.

Only technical options (host/port, data folder) stay in config.env.
Values from config.env / environment are used as the initial defaults.
"""
from __future__ import annotations

import os
from typing import Dict

from sqlalchemy.orm import Session

from .models import Setting

DEFAULTS: Dict[str, str] = {
    "shop_name": os.environ.get("POS_SHOP_NAME", "My Shop"),
    "shop_address": os.environ.get("POS_SHOP_ADDRESS", ""),
    "shop_phone": os.environ.get("POS_SHOP_PHONE", ""),
    "tax_number": "",
    "currency": os.environ.get("POS_CURRENCY", "$"),
    "receipt_footer": "Thank you for shopping with us!",
    "allow_negative_stock": os.environ.get("POS_ALLOW_NEGATIVE_STOCK", "0"),
    "setup_complete": "0",
}
BOOL_KEYS = {"allow_negative_stock", "setup_complete"}
PUBLIC_KEYS = ["shop_name", "shop_address", "shop_phone", "tax_number", "currency", "receipt_footer", "setup_complete"]


def _to_bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def get_all(db: Session) -> dict:
    values = dict(DEFAULTS)
    values.update({s.key: s.value for s in db.query(Setting).all()})
    return {k: (_to_bool(v) if k in BOOL_KEYS else v) for k, v in values.items()}


def get(db: Session, key: str):
    row = db.get(Setting, key)
    v = row.value if row else DEFAULTS.get(key, "")
    return _to_bool(v) if key in BOOL_KEYS else v


def set_many(db: Session, values: dict) -> None:
    for key, value in values.items():
        if key not in DEFAULTS or value is None:
            continue
        if isinstance(value, bool):
            value = "1" if value else "0"
        row = db.get(Setting, key)
        if row:
            row.value = str(value)
        else:
            db.add(Setting(key=key, value=str(value)))
