from fastapi import HTTPException
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.infrastructure.database.engine import engine

if engine is not None:
    AsyncSessionFactory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
else:
    AsyncSessionFactory = None


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a database session to API endpoints."""

    if AsyncSessionFactory is None:
        raise HTTPException(503, "Database is not configured.")

    async with AsyncSessionFactory() as session:
        yield session