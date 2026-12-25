import asyncio
import logging
from datetime import datetime, timezone
last_success=None
last_error=None
from backend.app.core.rate_limits import cleanup_quotas
from backend.app.services.worker_health import record_heartbeat
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.services.sla_monitor import monitor_one
from backend.app.services.execution_events import HANDLERS
from backend.app.services.outbox import process_one
from backend.app.services.live_communication import process_live_one
from backend.app.services.n8n_delivery_status import process_one as process_delivery_status_one
from backend.app.services.citizen_receipt import process_citizen_receipt
from backend.app.services.demo_agents import predictive_monitor,retry_unavailable_assignment
from backend.app.core.config import settings
from contextlib import suppress

async def run(factory=None, once=False):
    global last_success,last_error
    factory=factory or AsyncSessionFactory
    if factory is None: raise RuntimeError('Database not configured')
    idle_delay=2.0
    last_cleanup=0.0
    last_heartbeat=0.0
    heartbeat_state=None
    # Give startup checks and interactive requests priority over bulk indexing.
    next_index=asyncio.get_running_loop().time()+20
    index_task=None
    async def index_batch():
        try:
            from backend.app.agents.local_vector_index import populate_active_batch
            await populate_active_batch(factory,settings.local_embedding_model_path)
        except Exception:
            logging.warning('Offline evidence indexing unavailable')
    if not once:
        from backend.app.agents.tracing import langfuse_configured
        if langfuse_configured():
            from backend.app.services.langfuse_visibility import audit_recent
            asyncio.get_running_loop().run_in_executor(None, audit_recent)
    next_recovery=0
    next_workflow_recovery=0
    async def heartbeat(healthy):
        nonlocal last_heartbeat,heartbeat_state
        current=asyncio.get_running_loop().time()
        if heartbeat_state is healthy and last_heartbeat and current-last_heartbeat<30: return
        try:
            async with factory() as db: await record_heartbeat(db,healthy)
            last_heartbeat=current
            heartbeat_state=healthy
        except Exception:
            logging.warning('Worker heartbeat unavailable')
    try:
        while True:
            try:
                now=asyncio.get_running_loop().time()
                if not once and settings.local_embedding_model_path and now>=next_index and (index_task is None or index_task.done()):
                    index_task=asyncio.create_task(index_batch())
                    next_index=now+60
                if not settings.isolated_demo_mode and now-last_cleanup>=3600:
                    async with factory() as db: await cleanup_quotas(db)
                    last_cleanup=now
                # Citizen receipts are an independent external-delivery lane. Run them
                # before monitoring/automation so an unrelated subsystem failure cannot
                # starve the receipt queue for the entire iteration.
                healthy=True
                try:
                    receipt=await process_citizen_receipt(factory)
                    if not once and now>=next_recovery:
                        next_recovery=now+900
                        from backend.app.services.citizen_receipt import recover_receipts
                        await recover_receipts(factory)
                except Exception:
                    if once: raise
                    healthy=False
                    receipt=False
                    last_error=datetime.now(timezone.utc)
                    logging.exception('Citizen receipt processing failed')
                if not once and settings.n8n_outbox_mode and now>=next_workflow_recovery:
                    next_workflow_recovery=now+180
                    try:
                        from backend.app.services.n8n_completion import recover_workflows
                        await recover_workflows(factory)
                    except Exception:
                        healthy=False
                        last_error=datetime.now(timezone.utc)
                        logging.warning("Workflow recovery postponed")
                async with factory() as db: monitored=await monitor_one(db)
                if not monitored:
                    async with factory() as db: monitored=await predictive_monitor(db)
                if not monitored:
                    async with factory() as db: monitored=await retry_unavailable_assignment(db)
                status_export=False
                try:
                    for _ in range(4):
                        exported=await process_delivery_status_one(factory)
                        if not exported:break
                        status_export=True
                except Exception:
                    if once: raise
                    healthy=False
                    last_error=datetime.now(timezone.utc)
                    logging.warning('n8n delivery-status export postponed')
                live=False
                # Bound each batch; each delivery retains its own durable claim.
                for _ in range(4):
                    delivered=await process_live_one(factory)
                    if not delivered:break
                    live=True
                async with factory() as db: processed=await process_one(db,HANDLERS,quarantine_unknown=True)
                processed=processed or live or receipt or status_export
            except Exception:
                if once: raise
                last_error=datetime.now(timezone.utc)
                logging.exception('Execution worker iteration failed')
                await heartbeat(False)
                idle_delay=2.0
                await asyncio.sleep(5)
            else:
                if healthy:
                    last_success=datetime.now(timezone.utc)
                await heartbeat(healthy)
                if once: return
                if monitored or processed:
                    idle_delay=2.0
                    await asyncio.sleep(0.1)
                else:
                    await asyncio.sleep(idle_delay)
                    idle_delay=min(10.0,idle_delay*2)
    finally:
        if index_task is not None:
            index_task.cancel()
            with suppress(asyncio.CancelledError):
                await index_task

if __name__=='__main__': asyncio.run(run())
