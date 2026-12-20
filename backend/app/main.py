"""AgriVyaan backend - FastAPI application."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.limiter import limiter

from app.config import get_settings
from app.db import DatabaseNotConfiguredError
from app.routers import (
    auth, users, fields, soil, requests, scans, findings,
    reports, memory, risk, advice, agent, voice, ml, internal,
)

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
)
log = structlog.get_logger()



@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup", env=get_settings().env)
    yield
    log.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AgriVyaan Backend",
        version="0.1.0",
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

    @app.exception_handler(DatabaseNotConfiguredError)
    async def db_not_configured(request: Request, exc: DatabaseNotConfiguredError):
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "db_not_configured", "message": str(exc)}},
        )

    @app.exception_handler(Exception)
    async def supabase_key_error(request: Request, exc: Exception):
        msg = str(exc)
        if "Invalid API key" in msg or "supabase" in msg.lower() and ("api key" in msg.lower() or "apikey" in msg.lower()):
            return JSONResponse(
                status_code=503,
                content={"error": {"code": "db_config_error", "message": "Supabase URL/key is invalid. Check SUPABASE_URL and SUPABASE_SECRET_KEY in Render environment variables."}},
            )
        log.error("unhandled_exception", path=str(request.url), error=msg, request_id=getattr(request.state, "request_id", None))
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "An unexpected error occurred"}},
        )



    @app.get("/")
    def root():
        return {
            "status": "ok",
            "service": "agrivyaan-backend",
            "health": "/health",
            "api": "/v1",
        }

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "agrivyaan-backend"}

    # API v1 routers
    app.include_router(auth.router, prefix="/v1")
    app.include_router(users.router, prefix="/v1")
    app.include_router(fields.router, prefix="/v1")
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


