"""Administrator projections and independent machine-authenticated Prometheus scrape."""
import asyncio
import hmac
import os
from datetime import datetime,timezone,timedelta
from fastapi import APIRouter,Depends,Header,HTTPException,Response,BackgroundTasks
from sqlalchemy import select,func,text,literal_column
from backend.app.core.auth import principal
from backend.app.core.config import settings
from backend.app.core import devops_metrics,devops_tracing
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import engine
from backend.app.models.registry import AgentRun,AgentToolCall,OutboxEvent,WorkflowExecution
from backend.app.services.worker_health import shared_heartbeat,provider_observation
from backend.app.services.devops_github import observations,sha

router=APIRouter()
_last_scrape_at=None
def admin(actor):
    if not actor.user_id or not (actor.allows('intelligence:admin') or (actor.allows('devops:read') and not any(code=='field:assigned_only' for code,_ in actor.grants))):
        raise HTTPException(403,'Administrator permission required')

@router.get('/metrics',include_in_schema=False)
async def metrics(authorization:str|None=Header(default=None)):
    global _last_scrape_at
    secret=settings.devops_scrape_token
    if len(secret)<32:raise HTTPException(404,'Unavailable')
    if not authorization or len(authorization)>1024 or not hmac.compare_digest(authorization.encode(),('Bearer '+secret).encode()):
        raise HTTPException(403,'Permission denied')
    from backend.app.services.devops_probe import infrastructure_metrics
    infrastructure=await infrastructure_metrics()
    _last_scrape_at=datetime.now(timezone.utc)
    return Response(devops_metrics.prometheus_text()+infrastructure,media_type='text/plain; version=0.0.4',
        headers={'Cache-Control':'no-store, private'})

def counted(rows,allowed):
    return {key:int(value) for key,value in rows if key in allowed}

async def bounded_read(callback, timeout=4):
    """Each query owns its transaction; a failed statement cannot poison other checks."""
    async with asyncio.timeout(timeout):
        async with AsyncSessionFactory() as db:
            return await callback(db)


def configured_states():
    from backend.app.agents.tracing import langfuse_configured
    gemini=bool(os.getenv('GEMINI_API_KEY','').strip())
    langfuse=langfuse_configured()
    semantic=gemini
    return {'gemini':'configured_not_verified' if gemini else 'not_configured',
            'langfuse':'configured_not_verified' if langfuse else 'not_configured',
            'semantic_model':'configured_not_verified' if semantic else 'not_configured',
            'semantic_local':'configured_not_verified' if settings.local_embedding_model_path else 'not_configured'}


def diagnostic_status(value, configured, allowed):
    if configured=='not_configured':return configured
    return value if isinstance(value,str) and value in allowed else configured


async def database_snapshot():
    from time import monotonic
    from backend.app.services.provider_diagnostic import latest_diagnostic
    from backend.app.agents.gemini import PROVIDER_ERROR_CODES
    result={'state':'not_configured','worker':'unconfirmed',**configured_states(),'partial_failures':{}}
    if AsyncSessionFactory is None:return result

    async def observe(name, callback, apply, timeout=4):
        try:
            apply(await bounded_read(callback,timeout))
        except TimeoutError:
            result['partial_failures'][name]='timed_out'
        except Exception:
            result['partial_failures'][name]='unavailable'

    async def ping(db):
        start=monotonic()
        await db.execute(text('SELECT 1'))
        return round((monotonic()-start)*1000,1)

    await observe('database',ping,lambda value:result.update(state='connected',probe_ms=value),timeout=8)
    if result['state']!='connected':
        result['state']=result['partial_failures'].get('database','unavailable')
        return result
    if engine is not None:
        try:result['pool']={'checked_out':engine.pool.checkedout(),'size':engine.pool.size()}
        except Exception:pass

    def heartbeat_result(heartbeat):
        if not heartbeat:return
        recent=0<=(datetime.now(timezone.utc)-heartbeat['at']).total_seconds()<90
        result.update(worker=('healthy' if heartbeat['healthy'] else 'recent_error') if recent else 'stale',
                      worker_observed_at=heartbeat['at'])

    def provider_result(provider):
        if provider and result['gemini']!='not_configured':
            result.update(gemini='last_request_succeeded' if provider['healthy'] else 'last_request_failed',
                          gemini_observed_at=provider['at'],gemini_error_code=provider.get('error_code'))

    def diagnostic_result(diagnostic):
        if not diagnostic or diagnostic.get('status')!='completed':return
        try:
            at=datetime.fromisoformat(diagnostic['observed_at'])
            if at.tzinfo is None:return
        except (ValueError,TypeError,KeyError):return
        result['diagnostic_observed_at']=at
        result['diagnostic_stale']=(datetime.now(timezone.utc)-at).total_seconds()>3600
        result['langfuse_trace_reference']=diagnostic.get('langfuse_trace_reference')
        result['providers']=diagnostic.get('providers') or {}
        for probe in result['providers'].values():
            try:
                probe['stale']=(datetime.now(timezone.utc)-datetime.fromisoformat(probe['observed_at'])).total_seconds()>3600
            except (ValueError,TypeError,KeyError):
                probe['stale']=True
        result['langfuse']=diagnostic_status(diagnostic.get('langfuse'),result['langfuse'],
            {'verified','authentication_failed','submitted_unconfirmed','unconfirmed','timeout'})
        result['semantic_model']=diagnostic_status(diagnostic.get('semantic'),result['semantic_model'],
            {'verified','no_verified_matches','unconfirmed',*PROVIDER_ERROR_CODES})
        result['semantic_local']=diagnostic_status(diagnostic.get('semantic_local'),result['semantic_local'],
            {'verified','no_verified_matches','unconfirmed',*PROVIDER_ERROR_CODES})
        try:
            sampled=datetime.fromisoformat(diagnostic.get('gemini_observed_at') or diagnostic['observed_at'])
            if sampled.tzinfo is None:return
        except (ValueError,TypeError):return
        if not result.get('gemini_observed_at') or sampled>result['gemini_observed_at']:
            result['gemini']=diagnostic_status(diagnostic.get('gemini'),result['gemini'],
                {'verified','unconfirmed',*PROVIDER_ERROR_CODES})
            if result['gemini']!='not_configured':
                result['gemini_observed_at']=sampled
                result['gemini_error_code']=result['gemini'] if result['gemini'] in PROVIDER_ERROR_CODES else None

    # Do not run concurrent queries on the same AsyncSession.
    await asyncio.gather(
        observe('worker',shared_heartbeat,heartbeat_result),
        observe('gemini',provider_observation,provider_result))
    await observe('diagnostic',latest_diagnostic,diagnostic_result)

    now=datetime.now(timezone.utc)
    if result.get('diagnostic_stale'):
        for name in ('semantic_model','semantic_local','langfuse'):
            if result.get(name)!='not_configured':
                result[name]='stale'
    if result.get('gemini_observed_at') and (now-result['gemini_observed_at']).total_seconds()>3600:
        result.update(gemini='stale',gemini_error_code=None)
    since=now-timedelta(hours=24)
    async def aggregates(db):
        rows=(await db.execute(select(OutboxEvent.status,func.count()).group_by(OutboxEvent.status))).all()
        result['outbox']=counted(rows,{'pending','published','dead_letter'})
        result['workflows_24h']=counted((await db.execute(select(WorkflowExecution.status,func.count()).where(
            WorkflowExecution.created_at>=since).group_by(WorkflowExecution.status))).all(),
            {'running','completed','failed','pending','paused'})
        result['agents_24h']=counted((await db.execute(select(AgentRun.status,func.count()).where(
            AgentRun.created_at>=since).group_by(AgentRun.status))).all(),
            {'running','completed','failed','pending','cancelled'})
        tools=(await db.execute(select(func.count(AgentToolCall.id),func.avg(AgentToolCall.duration_ms)).where(
            AgentToolCall.created_at>=since))).one()
        result.update(tools_24h=int(tools[0]),tool_mean_ms_24h=round(float(tools[1]),1) if tools[1] is not None else None)
        result['oldest_due_event']=await db.scalar(select(func.min(OutboxEvent.available_at)).where(
            OutboxEvent.status=='pending',OutboxEvent.available_at<=now))
        # A constant unit avoids distinct asyncpg parameters for the SELECT/GROUP BY expression.
        hour=func.date_trunc(literal_column("'hour'"),OutboxEvent.updated_at)
        rows=(await db.execute(select(hour,func.count()).where(
            OutboxEvent.status=='dead_letter',OutboxEvent.updated_at>=since).group_by(hour).order_by(hour))).all()
        result['dead_letter_history']=[{'at':at,'count':int(count)} for at,count in rows]

    await observe('aggregates',aggregates,lambda _:None)
    return result

@router.get('/admin/devops')
async def dashboard(response:Response,actor=Depends(principal)):
    admin(actor);response.headers['Cache-Control']='no-store, private'
    from backend.app.core.rate_limits import take_quota
    await take_quota(str(actor.user_id),'devops',12)
    database=await database_snapshot()
    backend_sha=sha(os.getenv('RENDER_GIT_COMMIT')) or sha(settings.devops_release_sha)
    return {'observed_at':datetime.now(timezone.utc),'http':devops_metrics.snapshot(),
        'database':database,'release':{'version':settings.app_version,'sha':backend_sha,
            'source':'render_environment' if sha(os.getenv('RENDER_GIT_COMMIT')) else 'operator_configured' if backend_sha else 'unknown'},
        'telemetry':{'prometheus':('scrape_observed' if _last_scrape_at else 'configured_not_verified') if len(settings.devops_scrape_token)>=32 else 'not_configured',
            'prometheus_observed_at':_last_scrape_at,'otel':devops_tracing.status(),'otel_observed_at':devops_tracing.observed_at()},'limitations':['process_local_metrics','observations_not_uptime']}

@router.post('/admin/devops/diagnostics',status_code=202)
async def run_diagnostics(background:BackgroundTasks,actor=Depends(principal)):
    admin(actor)
    if not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Administrator permission required')
    from backend.app.core.rate_limits import take_quota
    from backend.app.services.provider_diagnostic import run_once
    await take_quota(str(actor.user_id),'devops_diagnostics',1)
    # Shared time bucket prevents duplicate runs across administrators and processes.
    key='manual-'+str(int(datetime.now(timezone.utc).timestamp())//300)
    background.add_task(run_once,key)
    return {'status':'accepted','run_id':key}

@router.get('/admin/devops/ci')
async def ci(response:Response,actor=Depends(principal)):
    admin(actor);response.headers['Cache-Control']='no-store, private'
    from backend.app.core.rate_limits import take_quota
    await take_quota(str(actor.user_id),'devops_ci',6)
    return await observations()
