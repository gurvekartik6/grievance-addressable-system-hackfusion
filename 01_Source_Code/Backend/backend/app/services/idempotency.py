"""Transactional idempotency helper for replayable authenticated commands."""
import hashlib
import json
from typing import Awaitable, Callable, Any
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import IdempotencyRecord


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


async def execute_idempotent(
    db,
    *,
    actor_id,
    scope: str,
    key: str,
    request_value: Any,
    operation: Callable[[], Awaitable[dict]],
) -> dict:
    """Execute once and persist the exact response in the same DB transaction.

    A timeout after commit is safe: retrying the same key and body returns the
    stored response. A key reused with a different body is a 409 conflict.
    """
    if not key or not key.strip() or len(key) > 200:
        raise HTTPException(422, "Invalid idempotency key")
    digest = canonical_hash(request_value)
    scoped = f"user:{actor_id}:{scope}"
    if len(scoped) > 120:
        raise HTTPException(422, "Invalid idempotency scope")
    async with db.begin():
        stmt = (
            insert(IdempotencyRecord)
            .values(scope=scoped, idempotency_key=key, request_hash=digest, status="in_progress")
            .on_conflict_do_nothing(index_elements=["scope", "idempotency_key"])
            .returning(IdempotencyRecord.id)
        )
        record_id = await db.scalar(stmt)
        if record_id is None:
            previous = await db.scalar(
                select(IdempotencyRecord)
                .where(IdempotencyRecord.scope == scoped, IdempotencyRecord.idempotency_key == key)
                .with_for_update()
            )
            if previous is None or previous.request_hash != digest or previous.status != "completed":
                raise HTTPException(409, "Idempotency conflict")
            if not isinstance(previous.response_snapshot, dict):
                raise HTTPException(409, "Idempotency response unavailable")
            return previous.response_snapshot
        result = await operation()
        if not isinstance(result, dict):
            raise HTTPException(500, "Invalid idempotent operation result")
        record = await db.get(IdempotencyRecord, record_id)
        record.status = "completed"
        record.response_snapshot = result
        return result
