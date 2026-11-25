
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from backend.app.api.v1.router import api_router
from backend.app.core.config import settings
from backend.app.core.error_handlers import register_exception_handlers
from backend.app.core.logging import configure_logging, get_logger
from backend.app.middleware.request_context import RequestContextMiddleware


configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown."""

    logger.info("JanSahayak AI application starting")

    yield

    logger.info("JanSahayak AI application shutting down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Agentic AI-powered public service operations platform",
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)

register_exception_handlers(app)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    return {
        "application": settings.app_name,
        "status": "running",
        "docs": "/docs",
    }

