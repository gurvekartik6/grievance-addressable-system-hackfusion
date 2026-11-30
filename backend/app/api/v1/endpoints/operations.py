"""Authorized aggregate operational health, governance and stage-duration projections."""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, and_
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (Grievance, GrievanceCategory, GrievanceStatusHistory, WorkflowExecution, OutboxEvent, SLARecord, PolicyVersion, AuditLog, WorkOrder)

router=APIRouter()

def authorize(actor):
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Administrator permission required')

@router.get('/admin/operations')
async def operations(actor=Depends(principal),db=Depends(get_db_session)):
    authorize(actor)
    now=datetime.now(timezone.utc)
    since=now-timedelta(days=30)
    # Exclude protected records from civic analytics. No complaint content or identities.
    eligible=select(Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(
        Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),
        GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False))
    statuses=(await db.execute(select(Grievance.status,func.count()).where(Grievance.id.in_(eligible)).group_by(Grievance.status))).all()
    slas=(await db.execute(select(SLARecord.status,func.count()).where(SLARecord.grievance_id.in_(eligible)).group_by(SLARecord.status))).all()
    orders=(await db.execute(select(WorkOrder.status,func.count()).where(WorkOrder.grievance_id.in_(eligible)).group_by(WorkOrder.status))).all()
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
    workflows=(await db.execute(select(WorkflowExecution.status,func.count()).group_by(WorkflowExecution.status))).all()
    events=(await db.execute(select(OutboxEvent.status,func.count()).group_by(OutboxEvent.status))).all()
    policies=(await db.scalars(select(PolicyVersion).order_by(PolicyVersion.policy_key,PolicyVersion.version).limit(200))).all()
    audit=(await db.execute(select(AuditLog.action,func.count()).where(AuditLog.created_at>=since).group_by(AuditLog.action))).all()
    return {'period_start':since,'period_end':now,'minimum_sample':5,
        'grievance_statuses':counts(statuses),'sla_statuses':counts(slas),'work_orders':counts(orders),
        'stage_durations':[{'stage':stage,'completed_intervals':int(n) if n>=5 else None,
            'mean_hours':round(float(hours),2) if n>=5 else None} for stage,n,hours in stages],
        'workflow_health':{s:int(n) for s,n in workflows},'outbox_health':{s:int(n) for s,n in events},
        'policies':[{'key':p.policy_key,'version':p.version,'status':p.status,'effective_from':p.effective_from,
            'effective_until':p.effective_until,'requires_human_review':p.rules.get('require_human_review') is True} for p in policies],
        'audit_activity':counts(audit),
        'limitations':['Operational data; protected cases excluded from civic metrics.','Null means fewer than five observations.','Stage durations use completed intervals only; open cases are not timed here.','These indicators do not establish individual misconduct.']}
