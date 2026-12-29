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
    next_policy_escalation=0
    async def heartbeat(healthy):
     ...[truncated]