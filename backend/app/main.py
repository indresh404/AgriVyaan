"""AgriVyaan backend - FastAPI application."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from postgrest.exceptions import APIError as PostgrestAPIError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.limiter import limiter

from app.config import get_settings
from app.db import DB, DatabaseNotConfiguredError
from app.routers import (
    auth, users, fields, crops, suggestions, soil, requests, scans, findings,
    reports, memory, risk, advice, agent, voice, ml, internal, explorer, disease, simulations,
    inquiries, disease_kb,
)

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
)
log = structlog.get_logger()


def _error_body(code: str, message: str, request_id: str | None = None, extra: dict | None = None) -> dict:
    body: dict = {"success": False, "error": {"code": code, "message": message}}
    if extra:
        body["error"].update(extra)
    if request_id:
        body["request_id"] = request_id
    return body


def _extract_http_error(detail, status_code: int) -> tuple[str, str]:
    """Normalise FastAPI detail (str or {'error': {...}}) into (code, message)."""
    if isinstance(detail, dict):
        err = detail.get("error") if isinstance(detail.get("error"), dict) else detail
        code = str(err.get("code") or f"http_{status_code}")
        message = str(err.get("message") or err.get("detail") or "Request failed")
        return code, message
    if isinstance(detail, str) and detail:
        default_codes = {
            400: "bad_request", 401: "unauthorized", 403: "forbidden",
            404: "not_found", 405: "method_not_allowed", 409: "conflict",
            429: "rate_limited",
        }
        return default_codes.get(status_code, f"http_{status_code}"), detail
    return f"http_{status_code}", "Request failed"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    log.info(
        "startup",
        env=settings.env,
        supabase_configured=settings.supabase_configured,
        sarvam_configured=settings.sarvam_configured,
        enable_hf_classifier=settings.enable_hf_classifier,
    )
    if settings.enable_hf_classifier:
        from app.services.ml.potato_classifier import get_potato_classifier

        classifier = get_potato_classifier()
        classifier.load()
    yield
    log.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AgriVyaan Backend",
        version="0.2.0",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        code, message = _extract_http_error(exc.detail, exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(code, message, getattr(request.state, "request_id", None)),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", []) if p != "body")
            errors.append({"field": loc, "message": str(err.get("msg", "Invalid value"))})
        return JSONResponse(
            status_code=422,
            content=_error_body(
                "validation_error",
                "Some fields are missing or invalid.",
                getattr(request.state, "request_id", None),
                {"details": errors},
            ),
        )

    @app.exception_handler(DatabaseNotConfiguredError)
    async def db_not_configured(request: Request, exc: DatabaseNotConfiguredError):
        return JSONResponse(
            status_code=503,
            content=_error_body(
                "db_not_configured",
                str(exc),
                getattr(request.state, "request_id", None),
            ),
        )

    def _unexpected_error_response(request: Request, exc: Exception) -> JSONResponse:
        msg = str(exc)
        request_id = getattr(request.state, "request_id", None)
        lower = msg.lower()
        if "could not find the table" in lower or "does not exist" in lower and "relation" in lower:
            table = ""
            try:
                table = msg.split("'public.")[1].split("'")[0]
            except Exception:
                pass
            return JSONResponse(
                status_code=503,
                content=_error_body(
                    "migration_required",
                    f"Database table '{table}' is missing. Run backend/migrations/002_crops_suggestions.sql in Supabase." if table
                    else "A required database table is missing. Run the SQL files in backend/migrations/ in Supabase.",
                    request_id,
                ),
            )
        if "invalid api key" in lower or ("supabase" in lower and ("api key" in lower or "apikey" in lower)):
            return JSONResponse(
                status_code=503,
                content=_error_body(
                    "db_config_error",
                    "Supabase URL/key is invalid. Check SUPABASE_URL and SUPABASE_SECRET_KEY in the backend environment variables.",
                    request_id,
                ),
            )
        log.error("unhandled_exception", path=str(request.url), error=msg, request_id=request_id)
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "An unexpected error occurred", request_id),
        )

    @app.exception_handler(PostgrestAPIError)
    async def postgrest_error(request: Request, exc: PostgrestAPIError):
        return _unexpected_error_response(request, exc)

    @app.exception_handler(Exception)
    async def supabase_key_error(request: Request, exc: Exception):
        return _unexpected_error_response(request, exc)

    @app.get("/")
    def root():
        return {
            "status": "ok",
            "service": "agrivyaan-backend",
            "version": "0.2.0",
            "health": "/health",
            "api": "/v1",
        }

    def _health_payload() -> dict:
        return {
            "status": "ok",
            "service": "agrivyaan-backend",
            "version": "0.2.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _config_payload() -> dict:
        s = get_settings()
        return {
            "status": "ok",
            "env": s.env,
            "is_production": s.is_production,
            "supabase_configured": s.supabase_configured,
            "llm_configured": s.llm_configured,
            "sarvam_configured": s.sarvam_configured,
            "llm_provider": s.llm_provider,
            "cors_origins_count": len(s.cors_origins_list),
            "docs_enabled": not s.is_production,
        }

    def _database_health() -> tuple[int, dict]:
        s = get_settings()
        if not s.supabase_configured:
            return 503, {
                "status": "degraded",
                "database": "not_configured",
                "message": "Supabase is not configured on the backend.",
            }
        try:
            DB().table("users").select("fid").limit(1).execute()
        except Exception as exc:
            log.error("health_database_failed", error=str(exc))
            return 503, {
                "status": "degraded",
                "database": "unavailable",
                "message": "Could not reach the database.",
            }
        migrations = {}
        for table in ("crops", "suggestions", "field_inquiries"):
            try:
                DB().table(table).select("*").limit(1).execute()
                migrations[table] = True
            except Exception:
                migrations[table] = False
        payload = {
            "status": "ok" if all(migrations.values()) else "ok_with_warnings",
            "database": "connected",
            "migrations": migrations,
            "migrations_pending": [t for t, ok in migrations.items() if not ok],
        }
        if not all(migrations.values()):
            payload["message"] = "Database connected, but some tables are missing. Run backend/migrations/002_crops_suggestions.sql in Supabase."
        return 200, payload

    @app.get("/health")
    def health():
        return _health_payload()

    @app.get("/health/database")
    def health_database():
        status_code, payload = _database_health()
        return JSONResponse(status_code=status_code, content=payload)

    @app.get("/health/config")
    def health_config():
        return _config_payload()

    # /v1 aliases so the Flutter app (base URL .../v1) can reach them too
    @app.get("/v1/health")
    def v1_health():
        return _health_payload()

    @app.get("/v1/health/database")
    def v1_health_database():
        status_code, payload = _database_health()
        return JSONResponse(status_code=status_code, content=payload)

    @app.get("/v1/health/config")
    def v1_health_config():
        return _config_payload()

    # API v1 routers
    app.include_router(auth.router, prefix="/v1")
    app.include_router(users.router, prefix="/v1")
    app.include_router(fields.router, prefix="/v1")
    app.include_router(crops.router, prefix="/v1")
    app.include_router(suggestions.router, prefix="/v1")
    app.include_router(soil.router, prefix="/v1")
    app.include_router(requests.router, prefix="/v1")
    app.include_router(scans.router, prefix="/v1")
    app.include_router(findings.router, prefix="/v1")
    app.include_router(reports.router, prefix="/v1")
    app.include_router(memory.router, prefix="/v1")
    app.include_router(risk.router, prefix="/v1")
    app.include_router(advice.router, prefix="/v1")
    app.include_router(agent.router, prefix="/v1")
    app.include_router(voice.router, prefix="/v1")
    app.include_router(ml.router, prefix="/v1")
    app.include_router(internal.router, prefix="/v1")
    app.include_router(explorer.router, prefix="/v1")
    app.include_router(disease.router, prefix="/v1")
    app.include_router(disease.router, prefix="/api")
    app.include_router(simulations.router, prefix="/v1")
    app.include_router(simulations.router, prefix="/api")
    app.include_router(inquiries.router, prefix="/v1")
    app.include_router(inquiries.router, prefix="/api")
    app.include_router(disease_kb.router, prefix="/v1")
    app.include_router(disease_kb.router, prefix="/api")

    # Static (AI explainer)
    from pathlib import Path
    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/ai-explained")
    def ai_explained():
        from fastapi.responses import FileResponse
        return FileResponse(str(static_dir / "ai_explained.html"))

    return app


app = create_app()
