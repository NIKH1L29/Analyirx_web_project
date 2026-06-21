"""
Main.py only handles middleware, exception handlers, lifespan, and router registration. Worker nodes, RAG ingestion and query processing are handled by dedicated files.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import documents, health, query
from app.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import get_logger, setup_logging
from app.db.models import Base
from app.db.session import engine

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: enable pgvector extension and create tables if they don't exist.
    For production, prefer Alembic migrations — this auto-create is fine for
    a 24-hour assignment demo.
    """
    setup_logging()
    logger.info("Starting %s [%s]", settings.app_name, settings.app_env)

    from sqlalchemy import text

    async with engine.begin() as conn:
        # pgvector extension must exist before creating vector columns
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database ready.")
    yield
    logger.info("Shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="RAG-powered Q&A API with pgvector retrieval and OpenAI LLM.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
    )

    # ── Middleware ───────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Exception handlers ───────────────────────────────────
    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "context": exc.context or None},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception")
        detail = str(exc) if settings.debug else "Internal server error."
        return JSONResponse(status_code=500, content={"detail": detail})

    # ── Routes ───────────────────────────────────────────────
    app.include_router(health.router)
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(query.router, prefix="/api/v1")

    return app


app = create_app()
