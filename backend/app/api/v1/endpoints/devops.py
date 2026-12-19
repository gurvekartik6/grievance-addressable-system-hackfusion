"""Administrator projections and independent machine-authenticated Prometheus scrape."""
import asyncio
import hmac
import os
from datetime import datetime,timezone,timedelta
from fastapi import APIRouter,Depends,Header,HTTPException,Response
from sqlalchemy import select,func,text
from backend.app.core.auth import principal
from backend.app.core.config import settings
from backend.app.core import devops_metrics,devops_tracing
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import engine
from backend.app.models.registry import AgentRun,AgentToolCall,OutboxEvent,WorkflowExecution
from backend.app.services.worker_health import shared_heartbeat,provider_observation
from backend.app.services.devops_github import observations,sha

router=APIRouter()
def admin(actor):
    if not actor.user_id or not (actor.allows('intelligence:admin') or (actor.allows('devops:read') and not any(code=='field:assigned_only' for code,_ in actor.grants))):
        raise HTTPException(403,'Administrator permission required')

@router.get('/metrics',include_in_schema=False)
async def metrics(authorization:str|None=Header(default=None)):
    secret=settings.devops_scrape_token
    if len(secret)<32:raise HTTPException(404,'Unavailable')
    if not authorization or len(authorization)>1024 or not hmac.compare_digest(authorization.encode(),('Bearer '+secret).encode()):
        raise HTTPException(403,'Permission denied')
    from backend.app.services.devops_probe import infrastructure_metrics
    infrastructure=await infrastructure_metrics()
    return Response(devops_metrics.prometheus_text()+infrastructure,media_type='text/plain; version=0.0.4',
        headers={'Cache-Control':'no-store, private'})

def counted(rows,allowed):
    return {key:int(value) for key,value in rows if key in allowed}

async def database_snapshot():
    if AsyncSessionFactory is None:return {'state':'not_configured'}
    from time import monotonic
    now=datetime.now(timezone.utc);since=now-timedelta(hours=24)
    async with AsyncSessionFactory() as db:
        start=monotonic()
        await db.execute(text('SELECT 1'))
        latency=round((monotonic()-start)*1000,1)
        heartbeat=await shared_heartbeat(db)
        provider=await provider_observation(db)
        recent=heartbeat and 0<=(now-heartbeat['at']).total_seconds()<90
        worker='healthy' if recent and heartbeat['healthy'] else 'recent_error' if recent else 'unconfirmed'
        rows=(await db.execute(select(OutboxEvent.status,func.count()).group_by(OutboxEvent.status))).all()
        outbox=counted(rows,{'pending','published','dead_letter'})
        workflows=counted((await db.execute(select(WorkflowExecution.status,func.count()).where(
            WorkflowExecution.created_at>=since).group_by(WorkflowExecution.status))).all(),
            {'running','completed','failed','pending','paused'})
        agents=counted((await db.execute(select(AgentRun.status,func.count()).where(
            AgentRun.created_at>=since).group_by(AgentRun.status))).all(),
            {'running','completed','failed','pending','cancelled'})
        tools=(await db.execute(select(func.count(AgentToolCall.id),func.avg(AgentToolCall.duration_ms)).where(
            AgentToolCall.created_at>=since))).one()
        oldest=await db.scalar(select(func.min(OutboxEvent.available_at)).where(OutboxEvent.status=='pending',OutboxEvent.available_at<=now))
        # Only counts and coarse timestamps; never IDs, subjects, payloads or exception text.
        recent_failures=(await db.execute(select(func.date_trunc('hour',OutboxEvent.updated_at),func.count()).where(
            OutboxEvent.status=='dead_letter',OutboxEvent.updated_at>=since).group_by(
            func.date_trunc('hour',OutboxEvent.updated_at)).order_by(func.date_trunc('hour',OutboxEvent.updated_at)))).all()
        pool=None
        if engine is not None:
            try:pool={'checked_out':engine.pool.checkedout(),'size':engine.pool.size()}
            except Exception:pass
        return {'state':'connected','probe_ms':latency,'pool':pool,'worker':worker,
            'worker_observed_at':heartbeat['at'] if heartbeat else None,
            'gemini':'not_configured' if not os.getenv('GEMINI_API_KEY') else 'last_request_succeeded' if provider and provider['healthy'] else 'last_request_failed' if provider else 'unconfirmed',
            'gemini_observed_at':provider['at'] if provider else None,
            'langfuse':'configured_not_verified' if os.getenv('LANGFUSE_ENABLED')=='1' and os.getenv('LANGFUSE_PUBLIC_KEY') and os.getenv('LANGFUSE_SECRET_KEY') else 'not_configured',
            'semantic_model':'configured_not_verified' if settings.local_embedding_model_path else 'not_configured',
            'outbox':outbox,'workflows_24h':workflows,'agents_24h':agents,
            'tools_24h':int(tools[0]),'tool_mean_ms_24h':round(float(tools[1]),1) if tools[1] is not None else None,
            'oldest_due_event':oldest,'dead_letter_history':[{'at':at,'count':int(count)} for at,count in recent_failures]}

@router.get('/admin/devops')
async def dashboard(response:Response,actor=Depends(principal)):
    admin(actor);response.headers['Cache-Control']='no-store, private'
    from backend.app.core.rate_limits import take_quota
    await take_quota(str(actor.user_id),'devops',12)
    try:database=await asyncio.wait_for(database_snapshot(),timeout=5)
    except Exception:database={'state':'unavailable'}
    backend_sha=sha(os.getenv('RENDER_GIT_COMMIT')) or sha(settings.devops_release_sha)
    return {'observed_at':datetime.now(timezone.utc),'http':devops_metrics.snapshot(),
        'database':database,'release':{'version':settings.app_version,'sha':backend_sha,
            'source':'render_environment' if sha(os.getenv('RENDER_GIT_COMMIT')) else 'operator_configured' if backend_sha else 'unknown'},
        'telemetry':{'prometheus':'configured_not_verified' if len(settings.devops_scrape_token)>=32 else 'not_configured',
            'otel':devops_tracing.status()},'limitations':['process_local_metrics','observations_not_uptime']}

@router.get('/admin/devops/ci')
async def ci(response:Response,actor=Depends(principal)):
    admin(actor);response.headers['Cache-Control']='no-store, private'
    from backend.app.core.rate_limits import take_quota
    await take_quota(str(actor.user_id),'devops_ci',6)
    return await observations()
