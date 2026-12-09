"""API de MiEmpresa.  Arranque:  uvicorn app.main:app --host 127.0.0.1 --port 8750"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import auth, company, deliverables_api, hr
from .db import init_db, session_scope
from .seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with session_scope() as db:
        seed(db)
    yield


app = FastAPI(title="MiEmpresa", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["authorization", "content-type"],
    max_age=600,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Strict-Transport-Security"] = "max-age=31536000"
    if not request.url.path.startswith("/api"):
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        )
    else:
        resp.headers["Cache-Control"] = "no-store"
    return resp


app.include_router(auth.router)
app.include_router(company.router)
app.include_router(hr.router)
app.include_router(deliverables_api.router)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.exception_handler(404)
async def not_found(request: Request, exc):
    if request.url.path.startswith("/api"):
        detail = getattr(exc, "detail", "No encontrado")
        return JSONResponse({"detail": detail}, status_code=404)
    index = config.STATIC_DIR / "index.html"
    if index.exists():  # SPA: cualquier ruta de la web devuelve index.html
        return FileResponse(index)
    return JSONResponse({"detail": "No encontrado"}, status_code=404)


if config.STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="web")
