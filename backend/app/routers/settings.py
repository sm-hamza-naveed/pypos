from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import backup, settings_store
from ..database import get_db
from ..models import User
from ..security import admin_only, hash_password

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsIn(BaseModel):
    shop_name: Optional[str] = Field(None, min_length=1, max_length=120)
    shop_address: Optional[str] = None
    shop_phone: Optional[str] = None
    tax_number: Optional[str] = None
    currency: Optional[str] = Field(None, min_length=1, max_length=8)
    receipt_footer: Optional[str] = None
    allow_negative_stock: Optional[bool] = None


class SetupIn(SettingsIn):
    shop_name: str = Field(min_length=1, max_length=120)
    currency: str = Field(min_length=1, max_length=8)
    admin_password: str = Field(min_length=6)


@router.get("/public")
def public_settings(db: Session = Depends(get_db)):
    """Shown on the login screen and receipts; no login required."""
    s = settings_store.get_all(db)
    return {k: s[k] for k in settings_store.PUBLIC_KEYS}


@router.get("", dependencies=[Depends(admin_only)])
def get_settings(db: Session = Depends(get_db)):
    return settings_store.get_all(db)


@router.put("", dependencies=[Depends(admin_only)])
def update_settings(data: SettingsIn, db: Session = Depends(get_db)):
    settings_store.set_many(db, data.model_dump(exclude_unset=True))
    db.commit()
    return settings_store.get_all(db)


@router.post("/setup")
def first_run_setup(data: SetupIn, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    """First-run wizard: shop details + replace the default admin password."""
    if settings_store.get(db, "setup_complete"):
        raise HTTPException(400, "Setup has already been completed")
    values = data.model_dump(exclude={"admin_password"}, exclude_unset=True)
    values["setup_complete"] = True
    settings_store.set_many(db, values)
    admin.password_hash = hash_password(data.admin_password)
    db.commit()
    return settings_store.get_all(db)


@router.get("/backups", dependencies=[Depends(admin_only)])
def list_backups():
    return {"folder": str(backup.BACKUP_DIR), "backups": backup.list_backups()}


@router.post("/backups", dependencies=[Depends(admin_only)])
def backup_now():
    try:
        path = backup.make_backup("manual")
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return {"name": path.name}


@router.get("/backups/{name}", dependencies=[Depends(admin_only)])
def download_backup(name: str):
    if "/" in name or "\\" in name or not name.startswith("pos-") or not name.endswith(".db"):
        raise HTTPException(400, "Invalid backup name")
    path = backup.BACKUP_DIR / name
    if not path.is_file():
        raise HTTPException(404, "Backup not found")
    return FileResponse(path, filename=name, media_type="application/octet-stream")
