"""Share short classification backoffs without holding a DB connection during inference."""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from backend.app.models.registry import IdempotencyRecord as Record

SCOPE = "operations:classification-cooldown"
BACKOFF = {"quota_exceeded", "provider_unavailable", "authentication_failed", "model_unavailable"}
log = logging.getLogger(__name__)


async def blocked(factory):
    async with factory() as db:
        return set(await db.scalars(select(Record.idempotency_key).where(
            Record.scope == SCOPE, Record.expires_at > func.now()
        )))


async def publish(factory, failures):
    # Consistent row order even if workers have different routing preferences.
    names = sorted({f["provider"] for f in failures if f["code"] in BACKOFF})
    if not names:
        return
    async with factory.begin() as db:
        for name in names:
            stmt = insert(Record).values(
                scope=SCOPE, idempotency_key=name, status="completed",
                request_hash=sha256(name.encode()).hexdigest(),
                expires_at=func.now() + timedelta(seconds=60),
            )
            await db.execute(stmt.on_conflict_do_update(
                index_elements=["scope", "idempotency_key"],
                set_={"expires_at": func.greatest(Record.expires_at, stmt.excluded.expires_at)}
            ))


@asynccontextmanager
async def shared_backoff(router):
    from backend.app.infrastructure.database.session import AsyncSessionFactory as factory

    if factory is None:
        yield
        return
    try:
        router.blocked = await asyncio.wait_for(blocked(factory), 2)
    except Exception as exc:
        log.warning("provider_backoff_read_failed %s", type(exc).__name__)
    try:
        yield
    finally:
        try:
            await asyncio.wait_for(publish(factory, router.failures), 2)
        except Exception as exc:
            log.warning("provider_backoff_write_failed %s", type(exc).__name__)
        router.blocked = set()
