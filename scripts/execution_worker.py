import asyncio
import logging
from datetime import datetime, timezone
last_success=None
last_error=None
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.services.execution import monitor_one,HANDLERS
from backend.app.services.outbox import process_one

async def run(factory=None, once=False):
    global last_success,last_error
    factory=factory or AsyncSessionFactory
    if factory is None: raise RuntimeError('Database not configured')
    while True:
        try:
            async with factory() as db: monitored=await monitor_one(db)
            async with factory() as db: processed=await process_one(db,HANDLERS,quarantine_unknown=True)
        except Exception:
            if once: raise
            last_error=datetime.now(timezone.utc)
            logging.error('Execution worker iteration failed')
            await asyncio.sleep(5)
        else:
            last_success=datetime.now(timezone.utc)
            if once: return
            await asyncio.sleep(0.1 if monitored or processed else 2)

if __name__=='__main__': asyncio.run(run())
