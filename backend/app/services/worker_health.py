"""Shared worker heartbeat stored in existing operational records."""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import IdempotencyRecord
from backend.app.core.config import settings

_SCOPE='operations:worker'
_KEY='execution-heartbeat'

async def record_heartbeat(db,success):
    if settings.environment!='production': return
    now=datetime.now(timezone.utc)
    async with db.begin():
        stmt=insert(IdempotencyRecord).values(scope=_SCOPE,idempotency_key=_KEY,request_hash=sha256(_KEY.encode()).hexdigest(),status='completed',response_snapshot={'observed_at':now.isoformat(),'healthy':success},expires_at=now+timedelta(days=7))
        stmt=stmt.on_conflict_do_update(index_elements=['scope','idempotency_key'],set_={'response_snapshot':stmt.excluded.response_snapshot,'expires_at':stmt.excluded.expires_at,'updated_at':now})
        await db.execute(stmt)

async def shared_heartbeat(db):
    row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==_SCOPE,IdempotencyRecord.idempotency_key==_KEY))
    if not row: return None
    data=row.response_snapshot or {}
    if not isinstance(data,dict): return None
    try: at=datetime.fromisoformat(data['observed_at'])
    except (KeyError,ValueError,TypeError): return None
    if at.tzinfo is None: return None
    at=at.astimezone(timezone.utc)
    return {'at':at,'healthy':data.get('healthy') is True}


async def record_provider_observation(success,error_code=None):
    from backend.app.agents.gemini import PROVIDER_ERROR_CODES
    code=error_code if error_code in PROVIDER_ERROR_CODES else None
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    if settings.environment!='production' or not AsyncSessionFactory: return
    now=datetime.now(timezone.utc)
    key='gemini-observation'
    try:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                stmt=insert(IdempotencyRecord).values(scope='operations:provider',idempotency_key=key,request_hash=sha256(key.encode()).hexdigest(),status='completed',response_snapshot={'observed_at':now.isoformat(),'healthy':success,'error_code':code},expires_at=now+timedelta(days=7))
                await db.execute(stmt.on_conflict_do_update(index_elements=['scope','idempotency_key'],set_={'response_snapshot':stmt.excluded.response_snapshot,'expires_at':stmt.excluded.expires_at,'updated_at':now}))
    except Exception:
        # Telemetry must not block the advisory response.
        return

async def provider_observation(db):
    row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope=='operations:provider',IdempotencyRecord.idempotency_key=='gemini-observation'))
    if not row: return None
    data=row.response_snapshot or {}
    if not isinstance(data,dict): return None
    try: at=datetime.fromisoformat(data['observed_at'])
    except (KeyError,ValueError,TypeError): return None
    if at.tzinfo is None: return None
    at=at.astimezone(timezone.utc)
    from backend.app.agents.gemini import PROVIDER_ERROR_CODES
    code=data.get('error_code')
    return {'at':at,'healthy':data.get('healthy') is True,'error_code':code if isinstance(code,str) and code in PROVIDER_ERROR_CODES else None}
