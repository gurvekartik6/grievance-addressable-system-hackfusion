"""Human-operated execution. All case mutations serialize on the grievance row."""
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, or_, func
from backend.app.models.registry import (Assignment, WorkOrder, WorkOrderDependency, Department, GrievanceCategory, GrievanceDepartment, HumanReview, AuditLog, OutboxEvent, SLARecord, Grievance, Notification)
from backend.app.services.governance import context, active_policy, snapshot_matches, transition
from backend.app.domain.policy import evaluate
from backend.app.services.field_access import require_assigned, require_supervisor
from backend.app.services.worker_isolation import case_filter,staff_filter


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


async def assign(db,gid,version,actor):
    require_supervisor(actor)
    async with db.begin():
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


async def create_order(db,gid,data,actor):
    async with db.begin():
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        target=data.department_id; authorize(actor,target,g,c)
        if not data.title.strip() or not data.instructions.strip(): deny('Work order title and instructions required')
        if g.status not in ('assigned','in_progress') or g.version!=data.version: deny()
        p=await approved(db,g,c,d)
        dep=await db.get(Department,target)
        route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id==target,GrievanceDepartment.confirmation_status=='confirmed'))
        if not dep or not dep.is_active or not route: deny('Confirmed active routing required')
        a=await acknowledged_assignment(db,gid,d)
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


async def update_order(db,gid,oid,data,actor):
    async with db.begin():
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        o=await db.scalar(select(WorkOrder).where(WorkOrder.id==oid,WorkOrder.grievance_id==gid).with_for_update())
        if not o: raise HTTPException(404,'Order unavailable')
        authorize(actor,o.department_id,g,c)
        if g.status not in ('assigned','in_progress') or o.version!=data.version: deny()
        p=await approved(db,g,c,d)
        assignment=await acknowledged_assignment(db,gid,d)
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


async def monitor_one(db):
    now=datetime.now(timezone.utc)
    async with db.begin():
        row=(await db.execute(select(Grievance,SLARecord).join(SLARecord,SLARecord.grievance_id==Grievance.id).where(case_filter(),Grievance.status.in_(['submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification','human_review','assignment_pending','assigned','in_progress','awaiting_dependency','resolution_proposed','disputed','reopened']), SLARecord.target_at<=now+timedelta(hours=24), SLARecord.status.not_in(['breached']), ((SLARecord.target_at<=now)|(SLARecord.status!='warning'))).order_by(SLARecord.target_at).limit(1).with_for_update(skip_locked=True,of=Grievance))).first()
        if not row: return False
        g,s=row; breached=s.target_at<=now; s.status='breached' if breached else 'warning'
        if breached:
            s.breached_at=now
            db.add(AuditLog(actor_type='system',action='execution.sla_breached',subject_type='grievance',subject_id=g.id,after_snapshot={'status':'breached'}))
        db.add(OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.sla_alert',payload={'grievance_id':str(g.id),'status':s.status}))
        return True


async def notify(db,event):
    from uuid import uuid5, NAMESPACE_URL
    from sqlalchemy.dialects.postgresql import insert
    async def in_app(*, citizen_id=None, user_id=None, template, payload):
        nid=uuid5(NAMESPACE_URL,f'jansahayak:in_app:{event.id}:{citizen_id or user_id}')
        await db.execute(insert(Notification).values(id=nid,citizen_id=citizen_id,recipient_user_id=user_id,channel='in_app',template_key=template,payload=payload,status='pending').on_conflict_do_nothing(index_elements=['id']))
    g=await db.get(Grievance,event.aggregate_id)
    c=await db.get(GrievanceCategory,g.category_id) if g else None
    from backend.app.services.demo_agents import enqueue_simulated
    from backend.app.services.live_communication import enqueue_live,enqueue_n8n
    from backend.app.core.config import settings
    if g and c and g.citizen_id:
        protected_case=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)
        await in_app(citizen_id=g.citizen_id,template=event.event_type,payload={} if protected_case else {'reference':g.public_reference})
        if not protected_case and settings.live_channels:
            await enqueue_live(db,event,g,c,citizen_id=g.citizen_id)
        if not protected_case and (settings.isolated_demo_mode or settings.simulated_channels):
            for channel in ('email','whatsapp','sms'):
                await enqueue_simulated(db,event,channel,citizen_id=g.citizen_id)
    if not g or not c or not c.responsible_department_id: return
    from backend.app.models.registry import User, UserRole, RolePermission, Permission
    from backend.app.core.auth import Principal
    d=c.responsible_department_id
    if settings.live_channels:await enqueue_n8n(db,event,g,c)
    if event.event_type in ('review.requested','lifecycle.resolution_proposed','lifecycle.disputed','lifecycle.reopened','lifecycle.clarification_answered','enrichment.manual_triage'):
        capabilities={'review:decide'}
    elif event.event_type in ('review.decision_recorded','execution.officer_designated','execution.officer_reassigned','execution.dependency_escalated','execution.support_confirmed','execution.support_requested','execution.support_cancelled'):
        capabilities={'execution:write'}
    elif event.event_type in ('execution.sla_alert','execution.assignment_unavailable'):
        capabilities={'review:decide','execution:write','intelligence:admin'}
    else: return
    departments={d}
    if event.event_type=='execution.dependency_escalated':
        from uuid import UUID
        departments.update(UUID(value) for value in event.payload.get('department_ids',[]))
    if event.event_type in ('execution.support_requested','execution.support_confirmed','execution.support_cancelled'):
        from uuid import UUID
        target=event.payload.get('department_id')
        if target: departments.add(UUID(target))
    rows=(await db.execute(select(UserRole.user_id,Permission.code,UserRole.scope_department_id).join(User,User.id==UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(staff_filter(User.id),User.is_active.is_(True),User.is_service_account.is_(False),Permission.code.in_(capabilities|{'review:sensitive','field:assigned_only'}),or_(UserRole.scope_department_id.is_(None),UserRole.scope_department_id.in_(departments))))).all()
    grants={}
    for uid,code,scope in rows: grants.setdefault(uid,set()).add((code,scope))
    protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)
    assigned=set((await db.scalars(select(Assignment.assignee_user_id).where(Assignment.grievance_id==g.id,Assignment.status=='assigned',Assignment.assignee_user_id.is_not(None)))).all())
    selected=None
    if settings.isolated_demo_mode and event.event_type in ('execution.officer_designated','execution.officer_reassigned','execution.sla_alert','review.decision_recorded','execution.assignment_unavailable'):
        from backend.app.models.registry import DepartmentMembership
        selected=set((await db.scalars(select(DepartmentMembership.user_id).where(DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='supervisor'))).all())
        selected.update(assigned)
    for uid,permissions in grants.items():
        if selected is not None and uid not in selected and not any(code=='intelligence:admin' for code,_ in permissions):continue
        target=Principal(frozenset(permissions),uid)
        if any(code=='field:assigned_only' for code,_ in permissions) and uid not in assigned:continue
        if any(target.allows(cap,department) and (not protected or target.allows('review:sensitive',department)) for cap in capabilities for department in departments):
            await in_app(user_id=uid,template='staff.queue_updated',payload={})
            if not protected and settings.live_channels:
                await enqueue_live(db,event,g,c,user_id=uid)
            if not protected and (settings.isolated_demo_mode or settings.simulated_channels):
                for channel in ('email','whatsapp','sms'):
                    await enqueue_simulated(db,event,channel,user_id=uid)
                if event.event_type in ('execution.officer_designated','execution.officer_reassigned'):
                    await enqueue_simulated(db,event,'mock_webhook',user_id=uid)

HANDLERS={name:notify for name in ('execution.assigned','execution.started','execution.order_created','execution.order_updated','execution.sla_alert')}
HANDLERS.update({name:notify for name in ('lifecycle.clarification_requested','lifecycle.clarification_answered','review.requested','review.decision_recorded','grievance.status_changed','enrichment.started','enrichment.manual_fallback','enrichment.manual_triage')})

HANDLERS.update({name:notify for name in ('lifecycle.resolution_proposed','lifecycle.resolved','lifecycle.closed','lifecycle.disputed','lifecycle.reopened','lifecycle.dispute_reviewed')})


async def coordinate(db,gid,data,actor):
    require_supervisor(actor)
    async with db.begin():
        g,c,d=await context(db,gid)
        authorize(actor,d,g,c)
        authorize(actor,data.department_id,g,c)
        if g.status not in ('assigned','in_progress') or g.version!=data.version or data.department_id==d: deny()
        p=await approved(db,g,c,d)
        dep=await db.get(Department,data.department_id)
        if not dep or not dep.is_active: deny('Department unavailable')
        route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id==data.department_id))
        if route:
            if route.involvement_type!='supporting' or route.confirmation_status=='confirmed': deny()
            route.confirmation_status='confirmed'
        else:
            db.add(GrievanceDepartment(grievance_id=gid,department_id=data.department_id,involvement_type='supporting',confirmation_status='confirmed'))
        g.version+=1
        record(db,g,actor,p,'execution.support_confirmed',{'department_id':str(data.department_id),'version':g.version})
        return {'version':g.version}

async def designate(db,gid,data,actor,reassign=False):
    from backend.app.models.registry import User, UserRole, RolePermission, Permission
    from backend.app.core.auth import Principal
    require_supervisor(actor)
    async with db.begin():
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

async def acknowledge(db,gid,version,actor):
    async with db.begin():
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

HANDLERS.update({name:notify for name in ('execution.support_confirmed','execution.officer_designated','execution.officer_reassigned','execution.assignment_acknowledged')})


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

HANDLERS['execution.dependency_escalated']=notify

from backend.app.services.enrichment import enrich
async def enrich_and_notify(db,event):
    await enrich(db,event)
    await notify(db,event)

HANDLERS['grievance.submitted']=enrich_and_notify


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
        if cancel:
            if not route or route.involvement_type!='supporting' or route.confirmation_status!='suggested': deny('Pending support request required')
            route.confirmation_status='cancelled'
            event='execution.support_cancelled'
        elif accept:
            if not route or route.involvement_type!='supporting' or route.confirmation_status!='suggested': deny('Pending support request required')
            route.confirmation_status='confirmed'
            event='execution.support_confirmed'
        else:
            if route:
                if route.involvement_type!='supporting' or route.confirmation_status!='cancelled': deny('Support route already exists')
                route.confirmation_status='suggested'
            else: db.add(GrievanceDepartment(grievance_id=gid,department_id=target,involvement_type='supporting',confirmation_status='suggested'))
            event='execution.support_requested'
        g.version+=1
        record(db,g,actor,p,event,{'department_id':str(target),'version':g.version})
        return {'version':g.version,'status':'cancelled' if cancel else 'confirmed' if accept else 'suggested'}

HANDLERS['execution.support_requested']=notify
HANDLERS['execution.support_cancelled']=notify

from backend.app.services.demo_agents import auto_assign,simulate_delivery
async def approved_dispatch(db,event):
    from backend.app.agents.tracing import trace_step
    with trace_step('assignment_selection'):
        await auto_assign(db,event)
    await notify(db,event)
HANDLERS['review.decision_recorded']=approved_dispatch
HANDLERS['communication.simulate']=simulate_delivery

HANDLERS['execution.assignment_unavailable']=notify


async def acknowledged_dispatch(db,event):
    from backend.app.services.routine_dispatch import dispatch
    from backend.app.agents.tracing import trace_step
    with trace_step('inspection_dispatch'):
        await dispatch(db,event)
    await notify(db,event)

HANDLERS['execution.assignment_acknowledged']=acknowledged_dispatch
