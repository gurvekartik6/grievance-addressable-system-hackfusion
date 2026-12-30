"""Rotate only the designated isolated staff credentials."""
import asyncio
import os
from getpass import getpass

from sqlalchemy import select, text
from backend.app.core.config import settings
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import dispose_database_engine
from backend.app.models.registry import User, ExternalIdentity, IdempotencyRecord
from backend.app.services.demo_identity import (
    account_specs, enabled, PROVIDER, SCOPE, password_hash, credential_key,
)
from scripts.isolated_target import require_isolated_target


async def reset(db, password):
    if not enabled():
        raise ValueError("Isolated demo mode required")
    require_isolated_target(settings.database_url)
    if len(password) < 12:
        raise ValueError("Use at least 12 characters")
    targets = [email for email, portal, *_ in account_specs() if portal != "citizen"]
    async with db.begin():
        await db.execute(text("SELECT pg_advisory_xact_lock(9050610)"))
        for email in targets:
            user = await db.scalar(select(User).join(
                ExternalIdentity, ExternalIdentity.user_id == User.id
            ).where(User.email == email, ExternalIdentity.provider == PROVIDER,
                    User.is_service_account.is_(False)))
            if user is None:
                raise ValueError("Missing isolated staff identity; seed first")
            row = await db.scalar(select(IdempotencyRecord).where(
                IdempotencyRecord.scope == SCOPE,
                IdempotencyRecord.idempotency_key == credential_key(email),
                IdempotencyRecord.resource_id == user.id,
                IdempotencyRecord.status == "completed",
            ).with_for_update())
            if row is None:
                raise ValueError("Missing isolated credential; transaction rolled back")
            row.response_snapshot = {"hash": await asyncio.to_thread(password_hash, password)}
    return len(targets)


async def main():
    if not enabled() or AsyncSessionFactory is None:
        raise RuntimeError("Isolated demo database required")
    password = os.getenv("JANSAHAYAK_DEMO_STAFF_PASSWORD") or getpass("New test-only staff password: ")
    try:
        async with AsyncSessionFactory() as db:
            count = await reset(db, password)
        print(f"Updated {count} isolated staff passwords; citizen credentials untouched")
    finally:
        await dispose_database_engine()


if __name__ == "__main__":
    asyncio.run(main())
