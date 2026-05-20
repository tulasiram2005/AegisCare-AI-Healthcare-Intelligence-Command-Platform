"""
FastAPI application entry point.
Configures middleware, routers, lifespan, and observability.
"""
from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.database import check_db_health, engine
from app.db.database import Base
from app.api.routes import facilities, idp, analytics, health

logger = get_logger(__name__)

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    configure_logging()
    logger.info("Starting Healthcare Intelligence Platform", version=settings.app_version)

    # Verify DB connectivity
    db_ok = await check_db_health()
    if not db_ok:
        logger.warning("Database not reachable at startup — check connection")

    # Initialize vector store (loads model)
    try:
        from app.services.rag.vector_store import get_vector_store
        vs = get_vector_store()
        logger.info("Vector store initialized", chunks=vs.total_chunks)
    except Exception as e:
        logger.warning("Vector store init failed", error=str(e))

    logger.info("Application ready")
    yield

    logger.info("Shutting down")
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Healthcare Intelligence Platform API",
        description="AI-powered healthcare intelligence for the Virtue Foundation",
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── Middleware ─────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Rate limiting
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Request timing middleware
    @app.middleware("http")
    async def add_timing_header(request: Request, call_next):
        start = time.monotonic()
        response = await call_next(request)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    # ── Routers ────────────────────────────────────────────────────────
    app.include_router(health.router, tags=["health"])
    app.include_router(
        facilities.router,
        prefix=f"{settings.api_v1_prefix}/facilities",
        tags=["facilities"],
    )
    app.include_router(
        idp.router,
        prefix=f"{settings.api_v1_prefix}/idp",
        tags=["idp-agents"],
    )
    app.include_router(
        analytics.router,
        prefix=f"{settings.api_v1_prefix}/analytics",
        tags=["analytics"],
    )

    # ── Global exception handler ───────────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled exception",
            path=str(request.url),
            method=request.method,
            error=str(exc),
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc) if settings.debug else "Contact support"},
        )

    return app


app = create_app()
