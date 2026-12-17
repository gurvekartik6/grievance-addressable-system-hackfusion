"""Department assignment options, current execution detail and support coordination."""
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_, and_, func
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import Grievance, GrievanceCategory, Department, User, UserRole, RolePermission, Permission, Assignment, WorkOrder, WorkOrderDependency
from backend.app.services.field_access import field_only, assigned_cases, require_assigned, require_supervisor
from backend.app.services.worker_isolation import case_filter, staff_filter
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
        eligible=select(UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Permission.code=='execution:write',or_(UserRole.scope_department_id.is_(None),UserRole.scope_department_id==d))
        q=select(User).where(staff_filter(User.id),User.id.in_(eligible),User.is_active.is_(True),User.is_service_account.is_(False))
        if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding:
            sensitive=select(UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Permission.code=='review:sensitive',or_(UserRole.scope_department_id.is_(None),UserRole.scope_department_id==d))
            q=q.where(User.id.in_(sensitive))
        from backend.app.models.registry import OfficerProfile
        workload=select(Assignment.assignee_user_id.label('uid'),func.count().label('n')).where(Assignment.status=='assigned').group_by(Assignment.assignee_user_id).subquery()
        ranked=(await db.execute(q.add_columns(OfficerProfile.max_active_workload,func.coalesce(workload.c.n,0)).join(OfficerProfile,OfficerProfile.user_id==User.id).outerjoin(workload,workload.c.uid==User.id).where(OfficerProfile.is_available.is_(True),func.coalesce(workload.c.n,0)<OfficerProfile.max_active_workload).order_by(func.coalesce(workload.c.n,0),User.display_name,User.id).limit(100))).all()
        return [{'id':str(u.id),'name':u.display_name,'active_workload':int(n),'capacity':capacity} for u,capacity,n in ranked]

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
            summaries.append({'id':str(o.id),'title':o.title if permitted else name+' — supporting work order','status':o.status,'department_id':str(o.department_id),'current_cycle':o.id in current_ids})
        return {'support_blocked':bool(support_blockers),'order_summaries':summaries,'reference':g.public_reference,'description':g.description,'category':c.name,'locality':g.locality_code,'status':g.status,'version':g.version,'due_at':g.due_at,'primary_department_id':str(d),'assignment':{'designated':bool(assignment.assignee_user_id),'acknowledged':bool(assignment.accepted_at),'assigned_to_me':assignment.assignee_user_id==actor.user_id} if assignment else None,'work_order_total':total,'work_order_completed':completed}


@router.get('/workspace/support-directory')
async def support_directory(actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not capabilities(actor)['department']: raise HTTPException(403,'Forbidden')
    rows=(await db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.name))).all()
    return [{'id':str(d.id),'name':d.name} for d in rows]


@router.get('/workspace/support-requests')
async def support_requests(actor=Depends(principal),db=Depends(get_db_session),offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100)):
    from backend.app.models.registry import GrievanceDepartment
    if not actor.user_id or not capabilities(actor)['department']: raise HTTPException(403,'Forbidden')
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
    assignments=(await db.scalars(select(Assignment).where(Assignment.grievance_id.in_(case_ids),Assignment.status=='assigned').order_by(Assignment.assigned_at.desc(),Assignment.id))).all() if case_ids else []
    by_case={}
    for assignment in assignments:by_case.setdefault((assignment.grievance_id,assignment.department_id),assignment)
    for route,g,c,name in rows:
        protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)
        can_accept=actor.allows('execution:write',route.department_id) and (not protected or actor.allows('review:sensitive',route.department_id))
        from backend.app.services.execution import cycle_order_filter
        assignment=by_case.get((g.id,c.responsible_department_id))
        ready=bool(assignment and assignment.assignee_user_id and assignment.accepted_at)
        own=[]
        if assignment and can_accept and route.confirmation_status=='confirmed':
            orders=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==g.id,WorkOrder.department_id==route.department_id,cycle_order_filter(assignment)).order_by(WorkOrder.created_at,WorkOrder.id).limit(100))).all()
            dependencies=(await db.execute(select(WorkOrderDependency.work_order_id,WorkOrder.due_at).join(WorkOrder,WorkOrder.id==WorkOrderDependency.depends_on_work_order_id).where(WorkOrderDependency.work_order_id.in_([o.id for o in orders]),WorkOrder.status!='completed'))).all() if orders else []
            blocked={oid for oid,_ in dependencies}
            now=datetime.now(timezone.utc)
            overdue={oid for oid,due in dependencies if due is not None and due<=now}
            for o in orders:
                own.append({'overdue_dependency':o.id in overdue,'id':str(o.id),'title':o.title,'instructions':o.instructions,'status':o.status,'version':o.version,'blocked':o.id in blocked})
        result.append({'execution_ready':ready,'id':str(route.id),'case_id':str(g.id),'reference':g.public_reference,'category':c.name,'version':g.version,'department_id':str(route.department_id),'department':name,'status':route.confirmation_status,'can_accept':can_accept and not field_only(actor),'can_cancel':not field_only(actor) and actor.allows('execution:write',c.responsible_department_id) and (not protected or actor.allows('review:sensitive',c.responsible_department_id)),'orders':own})
    return result
