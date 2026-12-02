"""
ALIP - Adaptive Learning Intelligence Platform: JSON API for the React frontend.

Run from the project root:  python -m uvicorn backend.main:app --port 8301
In production, either deploy separately (Render Static Site + Web Service with VITE_API_URL / FRONTEND_URL)
or build frontend/dist so this app serves both.
"""
import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from starlette.middleware.sessions import SessionMiddleware  # noqa: E402

from backend.database import migrate  # noqa: E402
from backend.routers import academic, auth, learning, materials, study  # noqa: E402
from backend.services import extraction, llm  # noqa: E402
from config import Config  # noqa: E402

logging.basicConfig(level=Config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("alip")

FRONTEND_PORT = os.environ.get("FRONTEND_PORT", "5301")
SECRET_KEY = os.environ.get("SECRET_KEY", Config.SECRET_KEY)
if SECRET_KEY in ("dev-secret-key-change-in-production", "change-me"):
    log.warning("SECRET_KEY is the default value. Set a long random SECRET_KEY in .env before deploying.")

allowed_origins = [f"http://localhost:{FRONTEND_PORT}", f"http://127.0.0.1:{FRONTEND_PORT}"]
if Config.FRONTEND_URL:
    for origin in Config.FRONTEND_URL.split(","):
        origin = origin.strip().rstrip("/")
        if origin and origin not in allowed_origins:
            allowed_origins.append(origin)

cross_site_https = Config.COOKIE_SECURE or Config.FRONTEND_URL.startswith("https://")

api = FastAPI(title="ALIP - Adaptive Learning Intelligence Platform API", docs_url="/api/docs", openapi_url="/api/openapi.json")
api.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
api.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    session_cookie="alip_session",
    same_site="none" if cross_site_https else "lax",
    https_only=cross_site_https,
    max_age=60 * 60 * 24 * 7,
)


@api.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@api.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Turn pydantic errors into one readable sentence for the UI."""
    first = exc.errors()[0] if exc.errors() else {}
    msg = str(first.get("msg", "Invalid request.")).removeprefix("Value error, ")
    field = ".".join(str(p) for p in first.get("loc", [])[1:])
    return JSONResponse(status_code=422, content={"detail": msg if not field or "must" in msg else f"{field}: {msg}"})


@api.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Please try again."})


app = api  # uvicorn backend.main:app

if not Config.DATABASE_URL:
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
if not (Config.SUPABASE_URL and Config.SUPABASE_SERVICE_ROLE_KEY):
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
migrate()

for r in (auth.router, academic.router, materials.router, learning.router, study.router):
    api.include_router(r)


@api.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_enabled": llm.available(),
        "ocr_enabled": extraction.ocr_available(),
        "model": llm.active_model_label(),
    }


# ------------------------------------------------- production static files

DIST = os.path.join(ROOT, "frontend", "dist")
if os.path.isdir(DIST):

    @api.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found."})
        candidate = os.path.realpath(os.path.join(DIST, full_path))
        if full_path and candidate.startswith(os.path.realpath(DIST) + os.sep) and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(DIST, "index.html"))
