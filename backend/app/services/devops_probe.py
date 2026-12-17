"""Coarse infrastructure-only gauges for independently authenticated scrapes."""
import asyncio
from datetime import datetime,timezone
from time import monotonic
from sqlalchemy import text
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.services.worker_health import shared_heartbeat

_lock=asyncio.Lock()
_cache=''
_observed=None

async def probe():
    if AsyncSessionFactory is None:return None,None
    async with AsyncSessionFactory() as db:
        await db.execute(text('SELECT 1'))
        heartbeat=await shared_heartbeat(db)
        if not heartbeat:
            return True,None
        age=(datetime.now(timezone.utc)-heartbeat['at']).total_seconds()
        return True,bool(heartbeat['healthy'] and 0<=age<90)

async def infrastructure_metrics():
    global _cache,_observed
    async with _lock:
        if _observed is not None and monotonic()-_observed<15:return _cache
        try:db,worker=await asyncio.wait_for(probe(),timeout=3)
        except Exception:db,worker=False,None
        lines=[]
        if db is not None:lines+=['# TYPE jansahayak_database_probe_success gauge',f'jansahayak_database_probe_success {int(db)}']
        if worker is not None:lines+=['# TYPE jansahayak_worker_recent_healthy gauge',f'jansahayak_worker_recent_healthy {int(worker)}']
        _cache='\n'.join(lines)+'\n' if lines else ''
        _observed=monotonic()
        return _cache
