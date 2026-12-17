"""Create a bounded inspection work order after an authorized acknowledgement."""
from uuid import uuid5, NAMESPACE_URL
from datetime import datetime, timezone
from backend.app.services.tool_records import record_tool
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.agents.local_intelligence import policy_signal
from backend.app.models.registry import (
    AuditLog, Citizen, Department, ExternalIdentity,
    GrievanceDepartment, OutboxEvent, User, WorkOrder,
)
from backend.app.services.demo_identity import PROVIDER


async def dispatch(db,event):
    started=datetime.now(timezone.utc)
    if not (settings.isolated_demo_mode or (settings.environment=='production' and settings.production_auto_inspection)):
        return
    from backend.app.services.governance import context
    from backend.app.services.execution import approved, acknowledged_assignment, cycle_order_filter
    g,c,d=await context(db,event.aggregate_id)
    if g.status not in ('assigned','in_progress') or g.version!=(event.payload or {}).get('version'):
        return
    if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or g.source_grievance_id is not None:
        return
    owner=await db.get(Citizen,g.citizen_id) if g.citizen_id else None
    user=await db.get(User,owner.user_id) if owner and owner.user_id else None
    if not user or not user.is_active or user.is_service_account:return
    if settings.isolated_demo_mode:
        if user.email!='citizen@jansahayak.example':return
        if not await db.scalar(select(ExternalIdentity.id).where(ExternalIdentity.user_id==user.id,
                ExternalIdentity.provider==PROVIDER,ExternalIdentity.subject==str(user.id))):return
    p=await approved(db,g,c,d)
    signal=policy_signal(g.description,c,(c.policy_metadata or {}).get('record'))
    # Human-approved assignment authorizes an inspection, not automatic closure.
    if signal.get('protected') or signal.get('urgent') is not False or signal.get('confidence_heuristic',0)<0.85 or g.priority not in ('low','normal','medium') or not g.description.strip() or not (g.locality_code or '').strip():
        return
    department=await db.get(Department,d)
    if not department or not department.is_active:return
    if settings.isolated_demo_mode == bool(department.is_real_contact):return
    assignment=await acknowledged_assignment(db,g.id,d)
    if str(assignment.id)!=(event.payload or {}).get('assignment_id'):
        return
    from backend.app.services.live_communication import staff_delivery_allowed
    assignee=await db.get(User,assignment.assignee_user_id)
    if not assignee or not assignee.is_active or assignee.is_service_account:return
    if not await staff_delivery_allowed(db,assignee.id,g,c,'execution.officer_designated'):return
    if await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id==g.id,cycle_order_filter(assignment)).limit(1)):
        return
    if await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,
            GrievanceDepartment.involvement_type=='supporting',
            GrievanceDepartment.confirmation_status.in_(['suggested','confirmed'])).limit(1)):
        return
    oid=uuid5(NAMESPACE_URL,f'jansahayak:inspection:{assignment.id}:{p.id}')
    db.add(WorkOrder(id=oid,grievance_id=g.id,department_id=d,assignment_id=assignment.id,
        work_order_number=str(oid),title='Inspect and verify reported issue',
        instructions=('Review the approved synthetic grievance and record demonstration evidence.' if settings.isolated_demo_mode else 'Review the approved grievance, inspect the reported conditions and record evidence. Do not mark completed without actual evidence.'),
        due_at=g.due_at))
    g.version+=1
    await record_tool(db,grievance_id=g.id,event_id=event.id,tool='dispatch_inspection',policy_id=p.id,confidence=signal['confidence_heuristic'],started_at=started)
    db.add_all([
        AuditLog(actor_type='system',action='execution.agent_order_created',subject_type='grievance',
            subject_id=g.id,policy_reference=str(p.id),after_snapshot={'order_id':str(oid),'version':g.version}),
        OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.order_created',
            payload={'order_id':str(oid),'version':g.version}),
    ])
