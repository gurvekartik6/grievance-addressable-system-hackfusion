"""Create a bounded inspection work order after an authorized acknowledgement."""
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.domain.policy import routine_gate
from backend.app.agents.local_intelligence import policy_signal
from backend.app.models.registry import (
    AIActionLog, AuditLog, Citizen, Department, ExternalIdentity,
    GrievanceDepartment, OutboxEvent, User, WorkOrder,
)
from backend.app.services.demo_identity import PROVIDER


async def dispatch(db,event):
    if not settings.isolated_demo_mode:
        return
    from backend.app.services.governance import context
    from backend.app.services.execution import approved, acknowledged_assignment, cycle_order_filter
    g,c,d=await context(db,event.aggregate_id)
    if g.status not in ('assigned','in_progress') or g.version!=(event.payload or {}).get('version'):
        return
    owner=await db.get(Citizen,g.citizen_id) if g.citizen_id else None
    user=await db.get(User,owner.user_id) if owner and owner.user_id else None
    if not user or not user.is_active or user.email!='citizen@jansahayak.example':
        return
    if not await db.scalar(select(ExternalIdentity.id).where(ExternalIdentity.user_id==user.id,
            ExternalIdentity.provider==PROVIDER,ExternalIdentity.subject==str(user.id))):
        return
    p=await approved(db,g,c,d)
    signal=policy_signal(g.description,c,(c.policy_metadata or {}).get('record'))
    if not routine_gate(p.rules,g,c,signal,isolated=True,missing_fields=[k for k,v in
            [('description',g.description),('locality',g.locality_code)] if not v or not v.strip()]):
        return
    department=await db.get(Department,d)
    if not department or not department.is_active or department.is_real_contact:
        return
    assignment=await acknowledged_assignment(db,g.id,d)
    if str(assignment.id)!=(event.payload or {}).get('assignment_id'):
        return
    if await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id==g.id,cycle_order_filter(assignment)).limit(1)):
        return
    if await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,
            GrievanceDepartment.involvement_type=='supporting',
            GrievanceDepartment.confirmation_status.in_(['suggested','confirmed'])).limit(1)):
        return
    oid=uuid5(NAMESPACE_URL,f'jansahayak:inspection:{assignment.id}:{p.id}')
    db.add(WorkOrder(id=oid,grievance_id=g.id,department_id=d,assignment_id=assignment.id,
        work_order_number=str(oid),title='Inspect and verify reported issue',
        instructions='Review the approved synthetic grievance, inspect the reported conditions and record evidence. Do not mark completed without actual demonstration evidence.',
        due_at=g.due_at))
    g.version+=1
    db.add_all([
        AIActionLog(actor_type='AI_SYSTEM',action_name='routine.dispatch_inspection',subject_type='grievance',
            subject_id=g.id,policy_version_id=p.id,policy_outcome='human_approved_routine_dispatch',
            confidence=signal['confidence_heuristic'],sanitized_summary='Inspection order created after authorized acknowledgement; no completion asserted.',outcome='success'),
        AuditLog(actor_type='system',action='execution.agent_order_created',subject_type='grievance',
            subject_id=g.id,policy_reference=str(p.id),after_snapshot={'order_id':str(oid),'version':g.version}),
        OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.order_created',
            payload={'order_id':str(oid),'version':g.version}),
    ])
