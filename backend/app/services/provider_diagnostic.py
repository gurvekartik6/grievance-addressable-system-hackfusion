"""Explicit one-shot operational diagnostic, using only vetted synthetic text.
Credentials stay in the deployed process. No grievance or identity data is read.
"""
import asyncio
import logging

from datetime import datetime,timezone,timedelta
from hashlib import sha256
from uuid import uuid4
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import IdempotencyRecord
from backend.app.agents.gemini import Gemini,GeminiFailure
from backend.app.agents.intelligence import assess_demo
from backend.app.agents.orchestration import semantic_demo
from backend.app.agents.tracing import langfuse_configured
from scripts.data_validation.validate import validate
from backend.app.core.config import settings

logger = logging.getLogger(__name__)
SCOPE='operations:ai-diagnostic'

async def claim(db,key):
    now=datetime.now(timezone.utc)
    stmt=insert(IdempotencyRecord).values(scope=SCOPE,idempotency_key=key,request_hash=sha256(key.encode()).hexdigest(),status='pending',response_snapshot={'status':'running','observed_at':now.isoformat()},expires_at=now+timedelta(days=30))
    return await db.scalar(stmt.on_conflict_do_nothing(index_elements=['scope','idempotency_key']).returning(IdempotencyRecord.id))

def create_trace(trace_id):
    # Explicit authentication, metadata-only span and flush.
    from langfuse import get_client
    if not langfuse_configured():
        return 'not_configured'
    client=get_client()
    if not client.auth_check(): return 'authentication_failed'
    with client.start_as_current_observation(name='synthetic-provider-diagnostic',as_type='span',trace_context={'trace_id':trace_id}) as span:
        actual_id=span.trace_id
    client.flush()
    return ('submitted',actual_id)

def trace_visible(trace_id):
    # Fetch by exact trace identifier; never return the trace payload.
    try:
        from backend.app.services.langfuse_visibility import trace_visible as visible
        return visible(trace_id)
    except TimeoutError:
        raise
    except Exception as exc:
        logger.warning('langfuse_visibility_failed: %s status=%s', type(exc).__name__, getattr(exc, 'code', None))
        return False

async def check_trace(trace_id):
    try:
        status=await asyncio.wait_for(asyncio.to_thread(create_trace,trace_id),timeout=35)
        if not isinstance(status,tuple):return status,trace_id
        _,trace_id=status
        # Ingestion is asynchronous even after flush. Allow a bounded visibility window.
        for attempt in range(5):
            if await asyncio.wait_for(asyncio.to_thread(trace_visible,trace_id),timeout=10):
                return 'verified',trace_id
            if attempt < 4:
                await asyncio.sleep(10)
        return 'submitted_unconfirmed',trace_id
    except asyncio.TimeoutError:
        return 'timeout',trace_id
    except Exception as exc:
        logger.warning('langfuse_diagnostic_failed: %s', type(exc).__name__)
        return 'unconfirmed',trace_id

async def run_once(key):
    if settings.environment!='production' or not key or len(key)>80:return
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.api.v1.endpoints.intelligence import eligible_rows
    from backend.app.services.worker_health import record_provider_observation
    from scripts.data_validation.loader import load_all_datasets
    # Only an explicitly enabled run is claimed; restarts cannot repeat a claimed ID.
    try:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                marker=await claim(db,key)
        if marker is None:return
    except Exception as exc:
        logger.error('provider_diagnostic_claim_failed: %s', type(exc).__name__)
        return
    result={'status':'completed','observed_at':datetime.now(timezone.utc).isoformat(),'gemini':'unconfirmed','semantic':'unconfirmed','langfuse':'unconfirmed'}
    # Classification and semantic retrieval have independent failure domains.
    try:
        datasets=load_all_datasets()
        if validate(datasets):raise ValueError('Invalid synthetic dataset')
        row=eligible_rows(datasets)[0]
    except Exception:
        row=None
    if row is not None:
        try:
            gemini=Gemini()
            await asyncio.wait_for(asyncio.to_thread(assess_demo,row['complaint_text'],datasets,gemini,
                external_processing_allowed=True),timeout=40)
            result['gemini']='verified'
            await record_provider_observation(True)
        except Exception as exc:
            code=exc.code if isinstance(exc,GeminiFailure) else 'assessment_failed'
            result['gemini']=code
            if isinstance(exc,GeminiFailure):result['gemini_diagnostics']=exc.diagnostics()
            await record_provider_observation(False,code)
        result['gemini_observed_at']=datetime.now(timezone.utc).isoformat()
        try:
            async with AsyncSessionFactory() as db:
                value=await asyncio.wait_for(semantic_demo(db,Gemini(),row['grievance_id'],datasets),timeout=45)
            result['semantic']='verified' if value.get('evidence') else 'no_verified_matches'
        except Exception as exc:
            result['semantic']=exc.code if isinstance(exc,GeminiFailure) else 'retrieval_unavailable'
        if settings.local_embedding_model_path:
            try:
                from backend.app.agents.local_vector_index import LocalEmbedder
                local=await asyncio.wait_for(asyncio.to_thread(LocalEmbedder,settings.local_embedding_model_path),timeout=15)
                async with AsyncSessionFactory() as db:
                    value=await asyncio.wait_for(semantic_demo(db,local,row['grievance_id'],datasets),timeout=30)
                result['semantic_local']='verified' if value.get('evidence') else 'no_verified_matches'
            except Exception as exc:
                result['semantic_local']=exc.code if isinstance(exc,GeminiFailure) else 'retrieval_unavailable'
    # Independent synthetic generation and embedding probes; no citizen data.
    from backend.app.agents.provider_router import ProviderRouter
    async def probe(provider, phase):
        started=datetime.now(timezone.utc)
        result={'status':'unconfirmed','phase':phase}
        try:
            adapter=ProviderRouter()
            if phase=='embedding':
                await asyncio.wait_for(asyncio.to_thread(adapter.embed,'Synthetic drainage diagnostic'),timeout=25)
            else:
                await asyncio.wait_for(asyncio.to_thread(adapter._classify,provider,'Synthetic test: blocked drain in Test Village.',{'test':'Blocked drainage'}),timeout=25)
            result['status']='verified'
        except GeminiFailure as exc:
            result.update(status=exc.code,diagnostics=exc.diagnostics())
        except asyncio.TimeoutError:
            result['status']='timeout'
        except Exception:
            result['status']='probe_failed'
        finished=datetime.now(timezone.utc)
        result.update(observed_at=finished.isoformat(),duration_ms=round((finished-started).total_seconds()*1000))
        return result
    names=('gemini','groq','openrouter','gemini_embedding')
    values=await asyncio.gather(*(probe('gemini' if name=='gemini_embedding' else name,'embedding' if name=='gemini_embedding' else 'classification') for name in names))
    result['providers']=dict(zip(names,values))
    for name, observation in result['providers'].items():
        logger.info('provider_probe name=%s status=%s duration_ms=%d details=%s',
                    name, observation['status'], observation['duration_ms'],
                    observation.get('diagnostics', {}))
    # Verify delivery separately even if Gemini fails.
    trace_id=uuid4().hex
    result['langfuse_trace_reference']=trace_id
    result['langfuse'],result['langfuse_trace_reference']=await check_trace(trace_id)
    logger.info('provider_diagnostic_complete langfuse=%s assessment=%s retrieval=%s',
                result['langfuse'], result['gemini'], result['semantic'])
    result['observed_at']=datetime.now(timezone.utc).isoformat()
    try:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                await db.execute(update(IdempotencyRecord).where(IdempotencyRecord.id==marker).values(status='completed',response_snapshot=result))
    except Exception as exc:
        logger.error('provider_diagnostic_persist_failed: %s', type(exc).__name__)
        return

async def latest_diagnostic(db):
    row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,IdempotencyRecord.status=='completed',IdempotencyRecord.expires_at>datetime.now(timezone.utc)).order_by(IdempotencyRecord.created_at.desc()).limit(1))
    if not row:return None
    data=row.response_snapshot or {}
    return {k:data.get(k) for k in ('status','observed_at','gemini','gemini_observed_at','semantic','semantic_local','langfuse','gemini_trace_reference','langfuse_trace_reference','gemini_diagnostics','providers')}


async def monitor(key, minutes):
    """Keep the explicit startup check one-shot unless recurring probes are enabled."""
    if minutes == 0:
        await run_once(key)
        return
    seconds = minutes * 60
    while True:
        # All replicas share the same unique DB claim per UTC window.
        window = int(datetime.now(timezone.utc).timestamp()) // seconds
        try:
            await run_once(f"scheduled-{window}")
        except Exception as exc:
            logger.error("provider_monitor_failed %s", type(exc).__name__)
        await asyncio.sleep(seconds)
