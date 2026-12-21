"""Transactional deadline monitoring, independent of officer execution mutations."""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from backend.app.models.registry import Grievance, SLARecord, AuditLog, OutboxEvent
from backend.app.services.worker_isolation import case_filter

async def monitor_one(db):
    now=datetime.now(timezone.utc)
    async with db.begin():
        row=(await db.execute(select(Grievance,SLARecord).join(SLARecord,SLARecord.grievance_id==Grievance.id).where(case_filter(),Grievance.status.in_(['submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification','human_review','assignment_pending','assigned','in_progress','awaiting_dependency','resolution_proposed','disputed','reopened']), SLARecord.target_at<=now+timedelta(hours=24), SLARecord.status.not_in(['breached']), ((SLARecord.target_at<=now)|(SLARecord.status!='warning'))).order_by(SLARecord.target_at).limit(1).with_for_update(skip_locked=True,of=Grievance))).first()
        if not row: return False
        g,s=row; breached=s.target_at<=now; s.status='breached' if breached else 'warning'
        if not breached:
            s.warning_at = now
        if breached:
            from backend.app.agents.tracing import trace_step
            with trace_step('sla_escalation'):
                s.breached_at=now
                db.add(AuditLog(actor_type='system',action='execution.sla_breached',subject_type='grievance',subject_id=g.id,after_snapshot={'status':'breached'}))
        db.add(OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.sla_alert',payload={'grievance_id':str(g.id),'status':s.status}))
        return True
