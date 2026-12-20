import asyncio
import ssl

from sqlalchemy import event, text
from time import monotonic
from hashlib import sha256
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.core.config import settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

engine = None

if settings.database_url:
    database_url = make_url(settings.database_url)

    # Convert the standard PostgreSQL URL to SQLAlchemy's asyncpg dialect.
    database_url = database_url.set(
        drivername="postgresql+asyncpg",
        query={
            key: value
            for key, value in database_url.query.items()
            if key not in {"sslmode", "channel_binding"}
        },
    )

    engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        pool_timeout=8,
        pool_use_lifo=True,
        pool_recycle=1800,
        connect_args={
            "ssl": ssl.create_default_context() if settings.database_ssl == "verify-full" else (False if settings.database_ssl == "disable" else settings.database_ssl),
            "timeout": 15,
        },
    )


if engine is not None:
    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def start_sql(conn, cursor, statement, parameters, context, many):
        context.sql_started = monotonic()

    @event.listens_for(engine.sync_engine, "after_cursor_execute")
    def finish_sql(conn, cursor, statement, parameters, context, many):
        elapsed = monotonic() - context.sql_started
        if elapsed >= 0.25:
            # Never log SQL literals, parameters, or request paths.
            fingerprint = sha256(statement.encode()).hexdigest()[:16]
            logger.warning("slow_sql fingerprint=%s duration_ms=%.1f", fingerprint, elapsed * 1000)


async def check_database_connection() -> bool:
    """Check whether PostgreSQL is reachable."""

    if engine is None:
        logger.error("Database URL is not configured.")
        return False

    try:
        async with asyncio.timeout(5):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))

        return True

    except Exception as exc:
        cause = exc.orig if hasattr(exc, "orig") else exc
        driver_error = getattr(cause, "__cause__", None)
        state = getattr(cause, "sqlstate", None) or getattr(driver_error, "sqlstate", None)
        safe_state = state if isinstance(state, str) and len(state) == 5 and state.isalnum() else "unknown"
        logger.warning(
            "Database connectivity check failed: exception=%s cause=%s driver=%s sqlstate=%s",
            type(exc).__name__, type(cause).__name__, type(driver_error).__name__, safe_state,
        )
        return False


async def dispose_database_engine() -> None:
    """Close all database connections gracefully."""

    if engine is not None:
        await engine.dispose()
        logger.info("Database connection pool disposed.")