import asyncio
import ssl
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.core.config import settings
from backend.app.infrastructure.database.base import Base
import backend.app.models  # noqa: F401

from backend.app.models.base import Base




# --------------------------------------------------
# Alembic Configuration
# --------------------------------------------------

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Import model metadata for migration autogeneration.
# target_metadata = Base.metadata
target_metadata = Base.metadata


# --------------------------------------------------
# Database URL
# --------------------------------------------------

def get_database_url():
    """Build an async PostgreSQL URL from application settings."""

    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")

    url = make_url(settings.database_url)

    # Use SQLAlchemy's asyncpg driver.
    return url.set(
        drivername="postgresql+asyncpg",
        query={
            key: value
            for key, value in url.query.items()
            if key not in {"sslmode", "channel_binding"}
        },
    )


# --------------------------------------------------
# Offline Migrations
# --------------------------------------------------

def run_migrations_offline():
    """Generate SQL migration statements without a live connection."""

    url = get_database_url()

    context.configure(
        url=url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# --------------------------------------------------
# Migration Execution
# --------------------------------------------------

def do_run_migrations(connection):
    """Run migrations using a synchronous Alembic connection."""

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# --------------------------------------------------
# Online Migrations
# --------------------------------------------------

async def run_async_migrations():
    """Connect to Neon and execute database migrations."""

    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    connectable = create_async_engine(
        get_database_url(),
        poolclass=pool.NullPool,
        connect_args={
            "ssl": ssl.create_default_context() if settings.database_ssl == "verify-full"
            else (False if settings.database_ssl == "disable" else settings.database_ssl),
        },
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online():
    """Run migrations using an asynchronous database connection."""

    asyncio.run(run_async_migrations())


# --------------------------------------------------
# Entry Point
# --------------------------------------------------

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()