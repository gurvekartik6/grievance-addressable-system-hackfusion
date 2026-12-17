"""PostgreSQL-backed fixed-window quotas for authenticated actions."""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from fastapi import HTTPException
from sqlalchemy import select,text,delete,or_
from backend.app.models.registry import IdempotencyRecord
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.core.config import settings

async def take_quota(subject,scope,limit,window_seconds=60):
    if settings.environment!='production' or not settings.distributed_rate_limits:
        return
    if AsyncSessionFactory is None:
        raise HTTPException(503,'Quota service unavailable')
    now=datetime.now(timezone.utc)
    window=int(now.timestamp())//window_seconds
    key=sha256(f'{scope}:{subject}'.encode()).hexdigest()
    bucket='rate_limit:'+scope
    async with AsyncSessionFactory() as db:
        async with db.begin():
            await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:bucket),hashtext(:key))'),{'bucket':bucket,'key':key})
            row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==bucket,IdempotencyRecord.idempotency_key==key).with_for_update())
            count=0 if not row or (row.response_snapshot or {}).get('window')!=window else int(row.response_snapshot.get('count',0))
            if count>=limit:
                raise HTTPException(429,'Request quota exceeded',headers={'Retry-After':str(max(1,(window+1)*window_seconds-int(now.timestamp())))})
            data={'window':window,'count':count+1}
            expiry=datetime.fromtimestamp((window+1)*window_seconds,tz=timezone.utc)+timedelta(days=1)
            if row:
                row.response_snapshot=data
                row.expires_at=expiry
            else:
                db.add(IdempotencyRecord(scope=bucket,idempotency_key=key,request_hash=key,status='completed',response_snapshot=data,expires_at=expiry))

async def cleanup_quotas(db):
    async with db.begin():
        await db.execute(delete(IdempotencyRecord).where(or_(IdempotencyRecord.scope.like('rate_limit:%'),IdempotencyRecord.scope.like('communication:inbound:%'),IdempotencyRecord.scope.like('communication:turn:%'),IdempotencyRecord.scope=='communication:provider_status'),IdempotencyRecord.expires_at<datetime.now(timezone.utc)))
