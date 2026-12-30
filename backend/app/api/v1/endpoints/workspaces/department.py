"""Department assignment options, current execution detail and support coordination."""
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_, and_, func
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import Grievance, GrievanceCategory, Department, User, Assignment, WorkOrder, WorkOrderDependency, AuditLog
from backend.app.services.field_access import field_only, assigned_cases, require_assigned, require_supervisor
from backend.app.services.worker_isolation import case_filter
from backend.app.services.governance import context
from backend.app.services.execution import authorize
from backend.app.api.v1.endpoints.workspaces.common import capabilities, department_scope

router = APIRouter()

@router.get('/workspace/grievances/{gid}/assignee-options')
async def assignee_options(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_supervisor(actor)
    async with db.begin():
        g,c,d=await context(db,gid)
        authorize(actor,d,g,c)
        from backend.app.services.staff_roles import roster
        return await roster(db,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
@router.get('/workspace/grievances/{gid}/department-detail')
async def department_detail(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        g,c,d=await context(db,gid)
        await require_assigned(db,actor,gid)
        authorize(actor,d,g,c)
        assignment=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned').order_by(Assignment.assigned_at.desc()).limit(1))
        from backend.app.models.registry import GrievanceDepartment
        from backend.app.services.execution import cycle_order_filter, unfinished_support
        current=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid,cycle_order_filter(assignment)))).all() if assignment else []
        total=len(current)
        completed=sum(o.status=='completed' for o in current)
        routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.involvement_type=='supporting'))).all()
        support_blockers=unfinished_support(routes,current)
        current_ids={o.id for o in current}
        summaries=[]
        for o,name in (await db.execute(select(WorkOrder,Department.name).join(Department,Department.id==WorkOrder.department_id).where(WorkOrder.grievance_id==gid).order_by(WorkOrder.created_at,WorkOrder.id).limit(100))).all():
            permitted=actor.allows('execution:write',o.department_id) and (not (g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding) or actor.allows('review:sensitive',o.department_id))
            summaries.append({'id':str(o.id),'title':o.title if permitted else name+' — supporting work order','status':o.status,'department_id':str(o.department_id),'current_cycle':o.id in current_ids,'version':o.version})
        assignee=await db.get(User,assignment.assignee_user_id) if assignment and assignment.assignee_user_id and not field_only(actor) else None
        return {'protected':bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding),
                'assignee_email':assignee.email if assignee else None,'assignee_name':assignee.display_name if assignee else None,
                'support_blocked':bool(support_blockers),'order_summaries':summaries,'reference':g.public_reference,'description':g.description,'category':c.name,'locality':g.locality_code,'priority':g.priority,'status':g.status,'version':g.version,'due_at':g.due_at,'primary_department_id':str(d),'assignment':{'designated':bool(assignment.assignee_user_id),'acknowledged':bool(assignment.accepted_at),'assigned_to_me':assignment.assignee_user_id==actor.user_id} if assignment else None,'work_order_total':total,'work_order_completed':completed}


@router.get('/workspace/support-directory')
async def support_directory(actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not capabilities(actor)['department']: raise HTTPException(403,'Forbidden')
    rows=(await db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.name))).all()
    return [{'id':str(d.id),'name':d.name} for d in rows]


@router.get('/workspace/support-requests')
async def support_requests(actor=Depends(principal),db=Depends(get_db_session),offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
    from backend.app.models.registry import GrievanceDepartment
    # Scoped field officers may read support requests for their assigned cases only.
    # The query below applies both department scope and the assigned-case restriction.
    if not actor.user_id or not any(code=='execution:write' for code, _scope in actor.grants): raise HTTPException(403,'Forbidden')
    target=GrievanceDepartment.department_id
    primary=GrievanceCategory.responsible_department_id
    ordinary=and_(Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False))
    q=select(GrievanceDepartment,Grievance,GrievanceCategory,Department.name).join(Grievance,Grievance.id==GrievanceDepartment.grievance_id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).join(Department,Department.id==target).where(
        case_filter(),GrievanceDepartment.involvement_type=='supporting',GrievanceDepartment.confirmation_status.in_(['suggested','confirmed']),Grievance.status.in_(['assigned','in_progress']),or_(
        and_(department_scope(actor,'execution:write',target),or_(ordinary,department_scope(actor,'review:sensitive',target))),
        and_(department_scope(actor,'execution:write',primary),or_(ordinary,department_scope(actor,'review:sensitive',primary)))))
    if field_only(actor): q=q.where(Grievance.id.in_(assigned_cases(actor)))
    rows=(await db.execute(q.order_by(GrievanceDepartment.created_at.desc(),GrievanceDepartment.id).offset(offset).limit(limit))).all()
    result=[]
    case_ids={g.id for _,g,_,_ in rows}
    request_events=(await db.scalars(select(AuditLog).where(
        AuditLog.subject_type=='grievance',AuditLog.subject_id.in_(case_ids),
        AuditLog.action=='execution.support_requested'
    ).order_by(AuditLog.created_at.desc(),AuditLog.id.desc()))).all() if case_ids else []
    request_details={}
    requester_ids={event.actor_user_id for event in request_events if event.actor_user_id}
    requesters={u.id:u.display_name for u in (await db.scalars(select(User).where(User.id.in_(requester_ids)))).all()} if requester_ids else {}
    for event in request_events:
        snapshot=event.after_snapshot or {}
        department_id=snapshot.get('department_id')
        if department_id:
            request_details.setdefault((event.subject_id,department_id),{'snapshot':snapshot,'requested_at':event.created_at,'requested_by':requesters.get(event.actor_user_id)})
    assignments=(await db.scalars(select(Assignment).where(Assignment.grievance_id.in_(case_ids),Assignment.status=='assigned').order_by(Assignment.assigned_at.desc(),Assignment.id))).all() if case_ids else []
    by_case={}
    for assignment in assignments:by_case.setdefault((assignment.grievance_id,assignment.department_id),assignment)
    from backend.app.services.execution import cycle_order_filter
    scopes=[]
    visible=[]
    for route,g,c,name in rows:
        protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)
        request=request_details.get((g.id,str(route.department_id)),{})
        details=request.get('snapshot',{}) if isinstance(request,dict) else {}
        justification=str(details.get('justification') or '').strip()
        required_action=str(details.get('required_action') or '').strip()
        legacy_unverified=len(justification)<15 or len(required_action)<10
        permitted=actor.allows('execution:write',route.department_id) and (not protected or actor.allows('review:sensitive',route.department_id))
        can_accept=permitted and not legacy_unverified
        assignment=by_case.get((g.id,c.responsible_department_id))
        can_cancel=(not field_only(actor) and
            actor.allows('execution:write',c.responsible_department_id) and
            (not protected or actor.allows('review:sensitive',c.responsible_department_id)) and
            (route.confirmation_status=='suggested' or legacy_unverified))
        visible.append((route,g,c,name,assignment,can_accept,protected,legacy_unverified,can_cancel,justification,required_action))
        if assignment and permitted and not legacy_unverified and route.confirmation_status=='confirmed':
            scopes.append(and_(WorkOrder.grievance_id==g.id,
                               WorkOrder.department_id==route.department_id,
                               cycle_order_filter(assignment)))
    orders_by_pair={}
    orders=[]
    if scopes:
        position=func.row_number().over(
            partition_by=(WorkOrder.grievance_id,WorkOrder.department_id),
            order_by=(WorkOrder.created_at,WorkOrder.id)).label('position')
        ranked=select(WorkOrder.id,position).where(or_(*scopes)).subquery()
        orders=(await db.scalars(select(WorkOrder).join(ranked,ranked.c.id==WorkOrder.id)
            .where(ranked.c.position<=100).order_by(WorkOrder.created_at,WorkOrder.id))).all()
        for order in orders:
            orders_by_pair.setdefault((order.grievance_id,order.department_id),[]).append(order)
    dependencies=(await db.execute(select(WorkOrderDependency.work_order_id,WorkOrder.due_at)
        .join(WorkOrder,WorkOrder.id==WorkOrderDependency.depends_on_work_order_id)
        .where(WorkOrderDependency.work_order_id.in_([o.id for o in orders]),
               WorkOrder.status!='completed'))).all() if orders else []
    blocked={oid for oid,_ in dependencies}
    now=datetime.now(timezone.utc)
    overdue={oid for oid,due in dependencies if due is not None and due<=now}
    for route,g,c,name,assignment,can_accept,protected,legacy_unverified,can_cancel,justification,required_action in visible:
        ready=bool(assignment and assignment.assignee_user_id and assignment.accepted_at)
        own=[]
        if assignment and can_accept and route.confirmation_status=='confirmed':
            for o in orders_by_pair.get((g.id,route.department_id),[]):
                own.append({'overdue_dependency':o.id in overdue,'id':str(o.id),'title':o.title,'instructions':o.instructions,'status':o.status,'version':o.version,'blocked':o.id in blocked})
        result.append({'execution_ready':ready,'id':str(route.id),'case_id':str(g.id),'reference':g.public_reference,'category':c.name,'version':g.version,'department_id':str(route.department_id),'department':name,'status':route.confirmation_status,'can_accept':can_accept and not field_only(actor),'can_cancel':can_cancel,'legacy_unverified':legacy_unverified,'justification':justification or None,'required_action':required_action or None,'requested_by':request.get('requested_by') if isinstance(request,dict) else None,'requested_at':request.get('requested_at') if isinstance(request,dict) else None,'orders':own})
    return result
