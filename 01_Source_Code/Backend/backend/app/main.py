import httpx
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import router as api_router
from backend.app.core.config import settings
from backend.app.core.error_handlers import register_exception_handlers
from backend.app.core.logging import configure_logging, get_logger
from backend.app.infrastructure.database.engine import (
    dispose_database_engine,
)
from backend.app.middleware.request_context import RequestContextMiddleware

# --------------------------------------------------
# Logging
# --------------------------------------------------

configure_logging()

logger = get_logger(__name__)


# --------------------------------------------------
# Application Lifecycle
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application startup and shutdown resources.
    """

    logger.info(
        "Starting %s version %s",
        settings.app_name,
        settings.app_version,
    )

    # Reuse the web service for the durable local worker on free-tier hosting.
    import asyncio
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.core.devops_tracing import start_tracing, stop_tracing
    start_tracing()
    # Reuse provider connections across citizen recordings.
    app.state.sarvam_http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(40.0, connect=5.0, pool=5.0),
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        follow_redirects=False,
        trust_env=False,
    )
    worker = None
    diagnostic = None
    directory_sync = None
    async def import_directory():
        from backend.app.services.staff_email import sync_directory
        try:
            async with AsyncSessionFactory() as db:
                count=await asyncio.wait_for(sync_directory(db),timeout=30)
                logger.info('Reference department contacts imported: %d',count)
        except Exception as exc:
            logger.warning('Reference directory import unavailable: %s',type(exc).__name__)
    if settings.environment=='production' and AsyncSessionFactory is not None:
        directory_sync=asyncio.create_task(import_directory())
    if (settings.environment == 'production' or settings.isolated_demo_mode) and settings.embedded_worker and AsyncSessionFactory is not None:
        from scripts.execution_worker import run
        worker = asyncio.create_task(run())
    if settings.environment=='production' and settings.ai_diagnostic_run_id and AsyncSessionFactory is not None:
        from backend.app.services.provider_diagnostic import monitor
        # One-shot unless recurring synthetic calls are explicitly enabled.
        from hashlib import sha256
        key='m47-'+sha256(settings.ai_diagnostic_run_id.encode()).hexdigest()
        diagnostic=asyncio.create_task(monitor(key, settings.ai_diagnostic_interval_minutes))
    try:
        yield
    finally:
        # Each background task is stopped independently, even if another has failed.
        for task in (directory_sync, diagnostic, worker):
            if task is None: continue
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                logger.warning('Background task stopped: %s',type(exc).__name__)
        await app.state.sarvam_http_client.aclose()
        await asyncio.to_thread(stop_tracing)
        await dispose_database_engine()
        logger.info('Application shutdown completed')

# --------------------------------------------------
# FastAPI Application
# --------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Agentic AI-powered public service "
        "and grievance operations platform."
    ),
    debug=settings.debug,
    lifespan=lifespan,
)


# --------------------------------------------------
# Middleware
# --------------------------------------------------

from backend.app.middleware.proposal_limit import ProposalLimitMiddleware
app.add_middleware(ProposalLimitMiddleware)
app.add_middleware(RequestContextMiddleware)
from backend.app.middleware.devops_metrics import MetricsMiddleware
app.add_middleware(MetricsMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST", "PATCH", "PUT"],
                   allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
                   expose_headers=["X-Request-ID", "Retry-After"])


# --------------------------------------------------
# Exception Handlers
# --------------------------------------------------

register_exception_handlers(app)


# --------------------------------------------------
# API Routes
# --------------------------------------------------

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)


# --------------------------------------------------
# Root Endpoint
# --------------------------------------------------

@app.get("/", tags=["Application"])
async def root():
    """
    Return basic application information.
    """

    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
    }