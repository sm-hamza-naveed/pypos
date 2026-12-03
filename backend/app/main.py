from __future__ import annotations

import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import models  # noqa: F401  (register tables)
from .backup import start_daily_backups
from . import __version__
from .config import frontend_dist, settings
from .database import Base, SessionLocal, engine
from .routers import auth, inventory, partners, products, purchases, reports, returns, sales
from .routers import settings as settings_router
from .security import hash_password

log = logging.getLogger("pos")


def init_db() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.scalar(select(models.User).limit(1)):
            db.add(
                models.User(
                    username="admin", full_name="Administrator", role="admin", password_hash=hash_password("admin123")
                )
            )
            db.commit()
            log.warning("Created default user admin / admin123 - change this password after first login!")


def create_app() -> FastAPI:
    init_db()
    app = FastAPI(title="PyPOS", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    # Allows the Vite dev server (npm run dev) to call the API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for r in (auth, products, partners, sales, returns, purchases, inventory, reports, settings_router):
        app.include_router(r.router)

    if os.environ.get("POS_AUTO_BACKUP", "1") == "1":
        start_daily_backups()

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": app.version}

    dist = frontend_dist()
    if dist:
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str, request: Request):
            if path.startswith("api/"):
                raise HTTPException(404)
            file = (dist / path).resolve()
            if path and file.is_file() and dist.resolve() in file.parents:
                return FileResponse(file)
            return FileResponse(dist / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        def no_ui():
            return JSONResponse({"message": "API running. Build the frontend (npm run build) to serve the UI."})

    return app


app = create_app()
