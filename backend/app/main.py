"""JUSTICE AI – FastAPI application entry point."""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db import Base, SessionLocal, engine
from app.routers import admin, analytics, assistant, auth, cases, complaints, consultations, dashboard, directory, documents, drafts, notifications, officer, users
from app.services.ai import get_engine
from app.services.seed import run_seed

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("justice_ai")
_stop = threading.Event()


def _maintenance_loop() -> None:
    """Every 10 minutes: consultation reminders. Once a day: data-retention policy."""
    from app.routers.consultations import send_due_reminders
    from app.services.retention import apply_retention

    ticks = 0
    while not _stop.wait(600):
        try:
            with SessionLocal() as db:
                n = send_due_reminders(db)
                if n:
                    log.info("sent %s consultation reminders", n)
                if ticks % 144 == 0:
                    log.info("retention: %s", apply_retention(db))
        except Exception as exc:  # pragma: no cover
            log.warning("maintenance job failed: %s", exc)
        ticks += 1


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(engine)  # dev convenience; Postgres uses Alembic migrations
    with SessionLocal() as db:
        run_seed(db)
    log.info("JUSTICE AI started – AI mode: %s", get_engine().mode)
    if settings.ENV != "test":
        threading.Thread(target=_maintenance_loop, daemon=True).start()
    yield
    _stop.set()


app = FastAPI(
    title="JUSTICE AI API",
    description="Legal rights, complaint & case preparation platform (Pakistan). Provides general legal information – not legal advice.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
    if request.url.path.startswith("/api/") and "Cache-Control" not in resp.headers:
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", []) if x not in ("body", "query", "path"))
        msg = str(e.get("msg", "Invalid value")).replace("Value error, ", "")
        errors.append({"field": loc, "message": msg})
    first = errors[0] if errors else {"field": "", "message": "Invalid input"}
    detail = f"{first['field']}: {first['message']}" if first["field"] else first["message"]
    return JSONResponse(status_code=422, content={"detail": detail, "errors": errors})


for r in (auth, users, complaints, directory, assistant, documents, cases, consultations, notifications, officer, admin, dashboard, drafts, analytics):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_mode": get_engine().mode, "version": app.version}


# --- Serve built frontend (single-service deployment, e.g. Railway) ---
from pathlib import Path as _Path
from fastapi.responses import FileResponse as _FileResponse
from fastapi.staticfiles import StaticFiles as _StaticFiles

_DIST = _Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST.is_dir():
    app.mount("/assets", _StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        candidate = _DIST / full_path
        if full_path and candidate.is_file():
            return _FileResponse(candidate)
        return _FileResponse(_DIST / "index.html")
