from contextlib import nullcontext
"""Human-operated execution. All case mutations serialize on the grievance row."""
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, func
from backend.app.models.registry import (Assignment, WorkOrder, WorkOrderDependency, Department, GrievanceDepartment, HumanReview, AuditLog, OutboxEvent)
from backend.app.services.governance import context, active_policy, snapshot_matches, transition
from backend.app.domain.policy import evaluate
from backend.app.services.field_access import require_assigned, require_supervisor
from backend.app.services.worker_isolation import staff_filter


def deny(message='Execution conflict'):
    raise HTTPException(409, message)


def authorize(actor, department, g, c):
    if not actor.user_id or not actor.allows('execution:write', department) or ((g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding) and not actor.allows('review:sensitive', department)):
        raise HTTPException(403, 'Execution permission required')


async def approved(db, g, c, d):
    p = await active_policy(db, c.id)
    try:
        result = evaluate(p.rules, g, c)
    except ValueError:
        deny('Unsupported policy')
    r = await db.scalar(select(HumanReview).where(HumanReview.subject_id==g.id, HumanReview.subject_type=='grievance', HumanReview.review_type=='assignment', HumanReview.status=='completed').order_by(HumanReview.reviewed_at.desc(), HumanReview.id.desc()).limit(1))
    if r is None or r.decision!='approve_for_assignment' or not snapshot_matches(r.evidence_snapshot,p,d,result):
        deny('Current human approval required')
    if g.status=='assignment_pending' and r.evidence_snapshot.get('grievance_version') != g.version-1:
        deny('Stale approval')
    return p


async def recommendation(db, gid, actor):
    async with db.begin():
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        authorize(actor,d,g,c)
        dep=await db.get(Department,d)
        if not dep or not dep.is_active: deny('Department unavailable')
        return {'department_id':str(d),'version':g.version,'advisory':True}


def check_edges(edges):
    graph={}
    for a,b in edges:
        graph.setdefault(a,set()).add(b)
    seen=set(); active=set()
    def visit(a):
        if a in active: deny('Dependency cycle')
        if a in seen: return
        active.add(a)
        for b in graph.get(a,()): visit(b)
        active.remove(a); seen.add(a)
    for a in graph: visit(a)


def record(db,g,actor,p,event,details):
    db.add_all([AuditLog(actor_user_id=actor.user_id,actor_type='user',action=event,subject_type='grievance',subject_id=g.id,policy_reference=str(p.id),correlation_id=str(uuid4()),after_snapshot=details),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type=event,payload={'grievance_id':str(g.id),**details})])


async def support_request_details(db,gid,target):
    event=await db.scalar(select(AuditLog).where(
        AuditLog.subject_type=='grievance',AuditLog.subject_id==gid,
        AuditLog.action=='execution.support_requested',
        AuditLog.after_snapshot['department_id'].astext==str(target)
    ).order_by(AuditLog.created_at.desc(),AuditLog.id.desc()).limit(1))
    snapshot=(event.after_snapshot or {}) if event else {}
    valid=(snapshot.get('department_id')==str(target)
        and len(str(snapshot.get('justification') or '').strip())>=15
        and len(str(snapshot.get('required_action') or '').strip())>=10)
    return snapshot if valid else {}


async def assign(db,gid,version,actor, *, transaction=True):
    require_supervisor(actor)
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid); authorize(actor,d,g,c)
        if g.status!='assignment_pending' or g.version!=version: deny()
        p=await approved(db,g,c,d)
        dep=await db.get(Department,d)
        if not dep or not dep.is_active: deny('Department unavailable')
        route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id==d))
        route.confirmation_status='confirmed'
        a=Assignment(id=uuid4(),grievance_id=gid,department_id=d,assigned_by_user_id=actor.user_id,assignment_reason='Human approved routing')
        db.add(a)
        transition(db,g,'assigned',actor,p,'execution.assigned')
        return {'assignment_id':str(a.id),'version':g.version}


async def acknowledged_assignment(db,gid,d):
    a=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned'))
    if not a or not a.assignee_user_id or not a.accepted_at:
        deny('Officer designation and acknowledgement required')
    return a


def cycle_order_filter(assignment):
    # The primary assignment begins a work cycle; support orders created after it
    # belong to that cycle. Historical work remains available for audit.
    return WorkOrder.created_at>=assignment.assigned_at


def unfinished_support(routes,orders):
    return any(r.confirmation_status=='suggested' or (r.confirmation_status=='confirmed' and not any(o.department_id==r.department_id and o.status=='completed' for o in orders)) for r in routes)


async def create_order(db,gid,data,actor, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        target=data.department_id; authorize(actor,target,g,c)
        if not data.title.strip() or not data.instructions.strip(): deny('Work order title and instructions required')
        if g.status not in ('assigned','in_progress') or g.version!=data.version: deny()
        p=await approved(db,g,c,d)
        dep=await db.get(Department,target)
        route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id==target,GrievanceDepartment.confirmation_status=='confirmed'))
        if not dep or not dep.is_active or not route: deny('Confirmed active routing required')
        if target==d and route.involvement_type!='primary': deny('Primary routing required')
        if target!=d:
            if route.involvement_type!='supporting' or not await support_request_details(db,gid,target):
                deny('Supporting route requires a documented justification and separate task')
        a=await acknowledged_assignment(db,gid,d)
        if target==d and a.assignee_user_id!=actor.user_id:
            raise HTTPException(403,'Assigned officer required')
        orders=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid))).all()
        if len(orders)>=100 or not set(data.dependencies)<= {o.id for o in orders if o.created_at>=a.assigned_at}: deny('Invalid dependencies or order limit')
        if data.dependencies:
            confirmed=set((await db.scalars(select(GrievanceDepartment.department_id).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.confirmation_status=='confirmed'))).all())
            if any(o.id in data.dependencies and o.department_id not in confirmed for o in orders): deny('Dependency requires confirmed routing')
        oid=uuid4()
        db.add(WorkOrder(id=oid,grievance_id=gid,department_id=target,assignment_id=a.id if target==d else None,work_order_number=str(oid),title=data.title.strip(),instructions=data.instructions.strip(),due_at=g.due_at))
        await db.flush()
        for depid in set(data.dependencies): db.add(WorkOrderDependency(work_order_id=oid,depends_on_work_order_id=depid))
        g.version+=1
        record(db,g,actor,p,'execution.order_created',{'order_id':str(oid),'version':g.version})
        return {'order_id':str(oid),'version':g.version}


async def update_order(db,gid,oid,data,actor, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        o=await db.scalar(select(WorkOrder).where(WorkOrder.id==oid,WorkOrder.grievance_id==gid).with_for_update())
        if not o: raise HTTPException(404,'Order unavailable')
        authorize(actor,o.department_id,g,c)
        if g.status not in ('assigned','in_progress') or o.version!=data.version: deny()
        p=await approved(db,g,c,d)
        assignment=await acknowledged_assignment(db,gid,d)
        if o.department_id!=d:
            route=await db.scalar(select(GrievanceDepartment).where(
                GrievanceDepartment.grievance_id==gid,
                GrievanceDepartment.department_id==o.department_id,
                GrievanceDepartment.involvement_type=='supporting',
                GrievanceDepartment.confirmation_status=='confirmed'))
            if not route or not await support_request_details(db,gid,o.department_id):
                deny('Supporting work requires a documented justification and separate task')
        if o.department_id==d and assignment.assignee_user_id!=actor.user_id:
            raise HTTPException(403,'Assigned officer required')
        if o.created_at<assignment.assigned_at: deny('Work order belongs to a previous cycle')
        if (o.status,data.status) not in {('created','in_progress'),('in_progress','completed')}: deny('Invalid order transition')
        pending=await db.scalar(select(WorkOrder.id).join(WorkOrderDependency,WorkOrderDependency.depends_on_work_order_id==WorkOrder.id).where(WorkOrderDependency.work_order_id==oid,WorkOrder.status!='completed').limit(1))
        if pending: deny('Mandatory dependency incomplete')
        o.status=data.status; o.version+=1
        if o.status=='completed': o.completed_at=datetime.now(timezone.utc)
        if g.status=='assigned': transition(db,g,'in_progress',actor,p,'execution.started')
        else: g.version+=1
        record(db,g,actor,p,'execution.order_updated',{'order_id':str(oid),'status':o.status,'version':o.version,'grievance_version':g.version})
        return {'version':o.version,'status':o.status}


async def coordinate(db,gid,data,actor):
    """Compatibility endpoint: legacy callers now create a request, never a direct confirmation."""
    return await request_support(db,gid,data,actor)

async def designate(db,gid,data,actor,reassign=False, *, transaction=True):
    from backend.app.models.registry import User, UserRole, RolePermission, Permission, Role, DepartmentMembership
    from backend.app.core.auth import Principal
    require_supervisor(actor)
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid)
        authorize(actor,d,g,c)
        if g.status not in ('assigned','in_progress') or g.version!=data.version: deny()
        p=await approved(db,g,c,d)
        a=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned'))
        if not a or (not reassign and a.assignee_user_id is not None) or (reassign and (a.assignee_user_id is None or a.assignee_user_id==data.assignee_user_id)):
            deny('Assignment unavailable or invalid reassignment')
        if not data.reason.strip(): deny('Assignment reason required')
        previous=a.assignee_user_id
        user=await db.scalar(select(User).where(User.id==data.assignee_user_id,staff_filter(User.id)).with_for_update())
        if not user or not user.is_active or user.is_service_account: deny('Assignee unavailable')
        from backend.app.services.staff_roles import OFFICERS
        from backend.app.core.config import settings
        roles=OFFICERS|({'demo_field'} if settings.isolated_demo_mode else set())
        if (user.id==actor.user_id or not user.email or not await db.scalar(select(UserRole.id)
                .join(Role,Role.id==UserRole.role_id)
                .join(DepartmentMembership,DepartmentMembership.user_id==UserRole.user_id)
                .where(UserRole.user_id==user.id,Role.code.in_(roles),UserRole.scope_department_id==d,
                    DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='officer'))):
            deny('Assignee unavailable')
        grants=(await db.execute(select(Permission.code,UserRole.scope_department_id).select_from(UserRole).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(UserRole.user_id==user.id))).all()
        authorize(Principal(frozenset(tuple(row) for row in grants),user.id),d,g,c)
        from backend.app.models.registry import OfficerProfile
        profile=await db.scalar(select(OfficerProfile).where(OfficerProfile.user_id==user.id))
        workload=await db.scalar(select(func.count()).select_from(Assignment).where(Assignment.assignee_user_id==user.id,Assignment.status=='assigned'))
        if not profile or not profile.is_available or workload>=profile.max_active_workload: deny('Assignee unavailable or workload capacity reached')
        a.assignee_user_id=user.id
        a.accepted_at=None
        a.assignment_reason=data.reason
        a.version+=1
        g.version+=1
        record(db,g,actor,p,'execution.officer_reassigned' if reassign else 'execution.officer_designated',{'assignment_id':str(a.id),'previous_assignee':str(previous) if previous else None,'version':g.version})
        return {'assignment_id':str(a.id),'version':g.version}

async def acknowledge(db,gid,version,actor, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        authorize(actor,d,g,c)
        if g.status not in ('assigned','in_progress') or g.version!=version: deny()
        p=await approved(db,g,c,d)
        a=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned'))
        if not a or a.assignee_user_id!=actor.user_id: raise HTTPException(403,'Assigned officer required')
        if a.accepted_at is not None: deny('Already acknowledged')
        a.accepted_at=datetime.now(timezone.utc)
        a.version+=1
        g.version+=1
        record(db,g,actor,p,'execution.assignment_acknowledged',{'assignment_id':str(a.id),'version':g.version})
        return {'version':g.version}


async def escalate_dependency(db,gid,oid,data,actor):
    """Escalate an overdue prerequisite without changing execution authorization."""
    require_supervisor(actor)
    async with db.begin():
        g,c,d=await context(db,gid)
        if g.status not in ('assigned','in_progress') or g.version!=data.version: deny()
        p=await approved(db,g,c,d)
        o=await db.scalar(select(WorkOrder).where(WorkOrder.id==oid,WorkOrder.grievance_id==gid))
        if not o or o.status=='completed': deny('Open work order required')
        authorize(actor,o.department_id,g,c)
        now=datetime.now(timezone.utc)
        blocked=(await db.scalars(select(WorkOrder).join(WorkOrderDependency,WorkOrderDependency.depends_on_work_order_id==WorkOrder.id).where(WorkOrderDependency.work_order_id==oid,WorkOrder.grievance_id==gid,WorkOrder.status!='completed',WorkOrder.due_at<=now))).all()
        if not blocked: deny('No overdue prerequisite')
        # Escalation reports a dependency, not a mutation of another department's work.
        confirmed=set((await db.scalars(select(GrievanceDepartment.department_id).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.confirmation_status=='confirmed'))).all())
        if o.department_id not in confirmed or any(item.department_id not in confirmed for item in blocked): deny('Confirmed routing required')
        previous=(await db.scalars(select(OutboxEvent).where(OutboxEvent.aggregate_id==gid,OutboxEvent.event_type=='execution.dependency_escalated'))).all()
        already={event.payload.get('order_id') for event in previous}
        if str(oid) in already: deny('Dependency escalation already recorded')
        g.version+=1
        record(db,g,actor,p,'execution.dependency_escalated',{'order_id':str(oid),'prerequisite_ids':[str(item.id) for item in blocked],'department_ids':sorted({str(o.department_id),*(str(item.department_id) for item in blocked)}),'version':g.version})
        return {'version':g.version,'escalated':True}


async def request_support(db,gid,data,actor,accept=False,cancel=False):
    """Separate primary request and target-department acceptance; never grant roles."""
    require_supervisor(actor)
    async with db.begin():
        g,c,d=await context(db,gid)
        target=data.department_id
        authorize(actor,target if accept else d,g,c)
        if target==d or g.status not in ('assigned','in_progress') or g.version!=data.version:
            deny('Support request state changed')
        p=await approved(db,g,c,d)
        department=await db.get(Department,target)
        if not department or (not cancel and not department.is_active): deny('Department unavailable')
        route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id==target).with_for_update())
        request_snapshot=await support_request_details(db,gid,target)
        has_justification=bool(request_snapshot)
        if cancel:
            if not route or route.involvement_type!='supporting': deny('Support route unavailable')
            legacy_unverified=not has_justification
            if route.confirmation_status!='suggested' and not (route.confirmation_status=='confirmed' and legacy_unverified):
                deny('Pending or unverified support route required')
            route.confirmation_status='cancelled'
            event='execution.support_cancelled'
        elif accept:
            if not route or route.involvement_type!='supporting' or route.confirmation_status!='suggested': deny('Pending support request required')
            if not has_justification: deny('A documented support justification and task are required')
            route.confirmation_status='confirmed'
            event='execution.support_confirmed'
        else:
            justification=str(getattr(data,'justification','') or '').strip()
            required_action=str(getattr(data,'required_action','') or '').strip()
            if len(justification)<15 or len(required_action)<10:
                deny('Explain why another department is necessary and specify its separate task')
            if route:
                if route.involvement_type!='supporting' or route.confirmation_status!='cancelled': deny('Support route already exists')
                route.confirmation_status='suggested'
            else: db.add(GrievanceDepartment(grievance_id=gid,department_id=target,involvement_type='supporting',confirmation_status='suggested'))
            event='execution.support_requested'
        g.version+=1
        details={'department_id':str(target),'version':g.version}
        if event=='execution.support_requested':
            details.update({'justification':justification,'required_action':required_action,'requesting_department_id':str(d)})
        record(db,g,actor,p,event,details)
        return {'version':g.version,'status':'cancelled' if cancel else 'confirmed' if accept else 'suggested'}

# Compatibility exports for existing worker, callers and regression suites.
from backend.app.services.sla_monitor import monitor_one
from backend.app.services.event_notifications import notify
from backend.app.services.execution_events import HANDLERS, enrich_and_notify, approved_dispatch, acknowledged_dispatch
