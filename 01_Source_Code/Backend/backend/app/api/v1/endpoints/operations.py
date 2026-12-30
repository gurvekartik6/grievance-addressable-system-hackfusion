"""Authorized aggregate operational health, governance and stage-duration projections."""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from uuid import UUID
import os
from sqlalchemy import select, func, literal, union_all
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (Grievance, GrievanceCategory, GrievanceStatusHistory, WorkflowExecution, OutboxEvent, SLARecord, PolicyVersion, AuditLog, WorkOrder, Department)

router=APIRouter()

def authorize(actor):
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Administrator permission required')

@router.get('/admin/operations')
async def operations(actor=Depends(principal),db=Depends(get_db_session),department_id:UUID|None=None,days:int=Query(30,ge=1,le=365)):
    authorize(actor)
    now=datetime.now(timezone.utc)
    # Direct calls in tests may use the FastAPI default descriptor.
    since=now-timedelta(days=days if isinstance(days,int) else 30)
    # Exclude protected records from civic analytics. No complaint content or identities.
    eligible=select(Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(
        Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),
        GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False))
    if department_id:
        eligible=eligible.where(GrievanceCategory.responsible_department_id==department_id)
    # Share a single protected-case snapshot across the grouped counts.
    eligible_ids=eligible.cte('eligible_ids')
    eligible=select(eligible_ids.c.id)
    def grouped(label, model, field=None):
        stmt=select(literal(label),model.status,func.count()).select_from(model)
        if field is not None:
            stmt=stmt.where(field.in_(eligible))
        return stmt.group_by(model.status)

    groups={key:[] for key in ('cases','sla','orders','workflow','events')}
    totals=union_all(
        grouped('cases',Grievance,Grievance.id),
        grouped('sla',SLARecord,SLARecord.grievance_id),
        grouped('orders',WorkOrder,WorkOrder.grievance_id),
        grouped('workflow',WorkflowExecution),
        grouped('events',OutboxEvent),
    )
    for kind,state,total in (await db.execute(totals)).all():
        groups[kind].append((state,total))
    statuses,slas,orders,workflows,events=groups.values()
    # Compute elapsed time from each recorded state to the next, not from submission date.
    h=select(GrievanceStatusHistory.grievance_id,GrievanceStatusHistory.new_status.label('stage'),
        GrievanceStatusHistory.created_at.label('started'),func.lead(GrievanceStatusHistory.created_at).over(
            partition_by=GrievanceStatusHistory.grievance_id,
            order_by=(GrievanceStatusHistory.created_at,GrievanceStatusHistory.id)).label('finished')).where(
                GrievanceStatusHistory.grievance_id.in_(eligible)).subquery()
    elapsed=func.extract('epoch',h.c.finished-h.c.started)/3600
    stages=(await db.execute(select(h.c.stage,func.count(),func.avg(elapsed)).where(
        h.c.finished.is_not(None),h.c.finished>=since,h.c.finished<=now).group_by(h.c.stage))).all()
    # Small samples are withheld rather than presented as reliable performance metrics.
    def counts(rows): return {name:int(n) if n>=5 else None for name,n in rows}
    # Agent metrics use the selected period and exclude protected cases.
    from backend.app.models.registry import AgentRun
    agent_rows=(await db.execute(select(AgentRun.status,func.count()).join(
        WorkflowExecution,AgentRun.workflow_execution_id==WorkflowExecution.id).where(
        WorkflowExecution.subject_type=='grievance',WorkflowExecution.subject_id.in_(eligible),
        AgentRun.started_at>=since,AgentRun.started_at<=now).group_by(AgentRun.status))).all()

    policies=(await db.scalars(select(PolicyVersion).order_by(PolicyVersion.policy_key,PolicyVersion.version).limit(200))).all()
    audit=(await db.execute(select(AuditLog.action,func.count()).where(AuditLog.created_at>=since).group_by(AuditLog.action))).all()
    department_rows=(await db.execute(select(Department.name,Grievance.status,func.count()).join(GrievanceCategory,GrievanceCategory.responsible_department_id==Department.id).join(Grievance,Grievance.category_id==GrievanceCategory.id).where(Grievance.id.in_(eligible)).group_by(Department.name,Grievance.status))).all()
    sla_rows=(await db.execute(select(Department.name,SLARecord.status,func.count()).select_from(Department).join(GrievanceCategory,GrievanceCategory.responsible_department_id==Department.id).join(Grievance,Grievance.category_id==GrievanceCategory.id).join(SLARecord,SLARecord.grievance_id==Grievance.id).where(Grievance.id.in_(eligible)).group_by(Department.name,SLARecord.status))).all()
    return {'department_sla':[{'department':name,'status':state,'count':int(n) if n>=5 else None} for name,state,n in sla_rows],'department_workload':[{'department':name,'status':status,'count':int(n) if n>=5 else None} for name,status,n in department_rows],'period_start':since,'period_end':now,'minimum_sample':5,
        'grievance_statuses':counts(statuses),'sla_statuses':counts(slas),'work_orders':counts(orders),
        'stage_durations':[{'stage':stage,'completed_intervals':int(n) if n>=5 else None,
            'mean_hours':round(float(hours),2) if n>=5 else None} for stage,n,hours in stages],
        'agent_health':counts(agent_rows),'workflow_health':{s:int(n) for s,n in workflows},'outbox_health':{s:int(n) for s,n in events},
        'policies':[{'key':p.policy_key,'version':p.version,'status':p.status,'effective_from':p.effective_from,
            'effective_until':p.effective_until,'requires_human_review':p.rules.get('require_human_review') is True} for p in policies],
        'audit_activity':counts(audit),
        'limitations':['Operational data; protected cases excluded from civic metrics.','Null means fewer than five observations.','Stage durations use completed intervals only; open cases are not timed here.','These indicators do not establish individual misconduct.']}


@router.get('/admin/service-health')
async def service_health(actor=Depends(principal),db=Depends(get_db_session)):
    authorize(actor)
    from backend.app.agents.tracing import langfuse_configured
    from scripts import execution_worker
    now=datetime.now(timezone.utc)
    oldest=await db.scalar(select(func.min(OutboxEvent.available_at)).where(OutboxEvent.status=='pending',OutboxEvent.available_at<=now))
    from backend.app.services.worker_health import shared_heartbeat,provider_observation
    heartbeat=await shared_heartbeat(db)
    ready=heartbeat['at'] if heartbeat and heartbeat['healthy'] else execution_worker.last_success
    recent=heartbeat and (now-heartbeat['at']).total_seconds()<90
    status=('recent_activity' if heartbeat['healthy'] else 'recent_error') if recent else ('recent_activity' if ready and (now-ready).total_seconds()<30 else 'unconfirmed')
    observed=await provider_observation(db)
    from backend.app.services.provider_diagnostic import latest_diagnostic
    diagnostic=await latest_diagnostic(db)
    provider_status=('last_request_succeeded' if observed['healthy'] else 'last_request_failed') if observed else 'unconfirmed'
    return {'provider_diagnostic':diagnostic,'gemini_status':provider_status,'gemini_error_code':observed.get('error_code') if observed else None,'gemini_observed_at':observed['at'] if observed else None,'gemini_configured':bool(os.getenv('GEMINI_API_KEY','').strip()),
        'langfuse_configured':langfuse_configured(),
        'worker_status':status,
        'worker_last_success':ready,'worker_last_error':execution_worker.last_error,'oldest_due_event':oldest}


@router.get('/admin/operations/failures')
async def failures(actor=Depends(principal),db=Depends(get_db_session),limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    authorize(actor)
    now=datetime.now(timezone.utc)
    events=(await db.scalars(select(OutboxEvent).where(OutboxEvent.status.in_(['pending','dead_letter'])).order_by(OutboxEvent.created_at,OutboxEvent.id).offset(offset).limit(limit))).all()
    workflows=(await db.scalars(select(WorkflowExecution).where(WorkflowExecution.status=='failed').order_by(WorkflowExecution.created_at.desc(),WorkflowExecution.id).offset(offset).limit(limit))).all()
    # No subject IDs, payloads, checkpoint data or raw exception details.
    return {'events':[{'type':e.event_type,'status':e.status,'attempts':e.attempt_count,'created_at':e.created_at,'overdue':e.available_at<=now} for e in events],
        'workflows':[{'type':w.workflow_type,'status':w.status,'error_code':w.last_error_code,'created_at':w.created_at} for w in workflows]}


@router.get('/admin/integrations')
async def integrations(actor=Depends(principal),db=Depends(get_db_session)):
    """Metadata-only provider evidence; live notification rows backed by a live outbox event."""
    authorize(actor)
    from backend.app.core.config import settings
    from backend.app.models.registry import Notification
    from backend.app.services.live_communication import EVENT, configured_channels
    now=datetime.now(timezone.utc)
    channels=configured_channels()
    states=('pending','provider_accepted','delivery_unknown','failed','delivered','workflow_completed','workflow_failed')
    since=now-timedelta(days=30)
    rows=(await db.execute(select(Notification.channel,Notification.status,func.count())
        .where(Notification.channel.in_(tuple(channels)),Notification.status.in_(states),
            Notification.created_at>=since,Notification.created_at<=now,
            select(OutboxEvent.id).where(OutboxEvent.aggregate_id==Notification.id,
                OutboxEvent.aggregate_type=='notification',OutboxEvent.event_type==EVENT).exists())
        .group_by(Notification.channel,Notification.status))).all()
    counts={(channel,status):int(count) for channel,status,count in rows}
    return {'live_enabled':settings.live_channels,'period_start':since,'period_end':now,
        'channels':[{'channel':channel,'configured':configured,
            'counts':{state:counts.get((channel,state),0) for state in states}}
            for channel,configured in channels.items()]}


@router.get('/admin/service-performance')
async def service_performance(actor=Depends(principal),db=Depends(get_db_session)):
    """Live service metrics. Exclude protected records and suppress small cohorts."""
    from backend.app.models.registry import ResolutionRecord
    from backend.app.services.worker_isolation import case_filter
    from sqlalchemy import Float, cast, case
    authorize(actor)
    now=datetime.now(timezone.utc)
    g,c,r=Grievance,GrievanceCategory,ResolutionRecord
    eligible=select(g.id).join(c,g.category_id==c.id).where(
        case_filter(),g.is_sensitive.is_(False),g.identity_hidden.is_(False),
        c.sensitive.is_(False),c.identity_hiding.is_(False))
    finished=g.status.in_(['resolved','closed'])
    overdue=(~finished) & (g.due_at<now)
    # Start from the department master so departments with no eligible grievances
    # remain visible. Keep protected-case filtering in the grievance JOIN condition:
    # moving it to WHERE would turn the LEFT JOIN back into an INNER JOIN.
    counts=(await db.execute(select(Department.name,func.count(g.id),func.count(g.id).filter(finished),
        func.count(g.id).filter(overdue)).select_from(Department)
        .outerjoin(c,c.responsible_department_id==Department.id)
        .outerjoin(g,(g.category_id==c.id)&(g.id.in_(eligible)))
        .group_by(Department.id,Department.name)
        # Rank by the real aggregate before applying disclosure. Suppressed cohorts
        # retain their true position without exposing their underlying count.
        .order_by(func.count(g.id).desc(),Department.name.asc()))).all()
    def disclose(value):
        return value if value>=5 or value==0 else None
    def summary(name,total,done,late):
        pending=total-done
        safe=disclose(done) is not None and disclose(pending) is not None
        return dict(department=name,total=disclose(total),resolved=done if safe else None,
                    pending=pending if safe else None,
                    overdue=disclose(late) if safe and disclose(pending-late) is not None else None)
    totals=summary('',sum(x[1] for x in counts),sum(x[2] for x in counts),sum(x[3] for x in counts))
    # SLA compliance among currently resolved complaints with a known target.
    month=func.date_trunc('month',func.timezone('Asia/Kolkata',r.resolved_at))
    history=(await db.execute(select(month,func.count(),func.count().filter(r.resolved_at<=g.due_at))
        .select_from(g).join(r,r.grievance_id==g.id).where(g.id.in_(eligible),finished,
        g.due_at.is_not(None),r.resolved_at<=now).group_by(month).order_by(month.desc()).limit(12))).all()
    # Return only coarse 0.1-degree cells shared by at least five distinct citizens.
    def cell(key):
        # Support both the original top-level intake shape and the nested
        # citizen_evidence shape used by site-evidence updates.
        nested=g.location_data['citizen_evidence'][key].astext
        legacy=g.location_data[key].astext
        raw=func.coalesce(nested,legacy)
        number=case((raw.op('~')(r'^-?[0-9]{1,3}([.][0-9]{1,8})?
    grid=select(cell('latitude').label('y'),cell('longitude').label('x'),g.citizen_id.label('owner')).where(g.id.in_(eligible)).subquery()
    cells=(await db.execute(select(grid.c.y,grid.c.x,func.count()).where(
        grid.c.y.between(-900,899),grid.c.x.between(-1800,1799)).group_by(grid.c.y,grid.c.x)
        .having(func.count(func.distinct(grid.c.owner))>=5).order_by(func.count().desc(),grid.c.y,grid.c.x).limit(100))).all()
    return {'totals':totals,'departments':[summary(*row) for row in counts],
            'months':[{'month':m.strftime('%Y-%m'),'total':n,'on_time':disclose(k)}
                      for m,n,k in reversed(history) if n>=5 and disclose(n-k) is not None],
            'cells':[{'lat':(y+.5)/10,'lon':(x+.5)/10,'count':n} for y,x,n in cells],
            'as_of':now}
),cast(raw,Float)),else_=None)
        return func.floor(number*10)
    grid=select(cell('latitude').label('y'),cell('longitude').label('x'),g.citizen_id.label('owner')).where(g.id.in_(eligible)).subquery()
    cells=(await db.execute(select(grid.c.y,grid.c.x,func.count()).where(
        grid.c.y.between(-900,899),grid.c.x.between(-1800,1799)).group_by(grid.c.y,grid.c.x)
        .having(func.count(func.distinct(grid.c.owner))>=5).order_by(func.count().desc(),grid.c.y,grid.c.x).limit(100))).all()
    return {'totals':totals,'departments':[summary(*row) for row in counts],
            'months':[{'month':m.strftime('%Y-%m'),'total':n,'on_time':disclose(k)}
                      for m,n,k in reversed(history) if n>=5 and disclose(n-k) is not None],
            'cells':[{'lat':(y+.5)/10,'lon':(x+.5)/10,'count':n} for y,x,n in cells],
            'as_of':now}
