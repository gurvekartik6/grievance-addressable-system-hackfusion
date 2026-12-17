"""Read-only workspace projections; never return internal notes or notification payloads."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, or_, and_, false, func
from sqlalchemy.orm import aliased
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (Citizen, Grievance, GrievanceCategory, GrievanceStatusHistory, Notification, WorkOrder, WorkOrderDependency)

router = APIRouter()
from backend.app.services.field_access import field_only, assigned_cases, require_assigned, require_supervisor
from backend.app.services.worker_isolation import case_filter, staff_filter

def capabilities(actor):
    codes = {code for code, scope in actor.grants}
    return {'citizen': actor.allows('citizen:self'), 'officer': 'review:decide' in codes,
            'department': 'execution:write' in codes, 'admin': actor.allows('intelligence:admin')}

def scope_filter(actor, capability):
    if actor.allows(capability):
        return True
    return WorkOrder.department_id.in_([scope for code, scope in actor.grants if code == capability and scope is not None])

@router.get('/workspace/access')
async def access(actor=Depends(principal)):
    return capabilities(actor)

@router.get('/workspace/role-context')
async def role_context(actor=Depends(principal)):
    # Only return the caller's own role category, not grants, identities or other accounts.
    role = None
    if capabilities(actor)['department']:
        role = 'field' if field_only(actor) else 'supervisor' if any(code=='department:supervise' for code,_ in actor.grants) else 'department'
    return {'department_role': role}

PUBLIC_STATES = {'submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification','human_review','assignment_pending','assigned','in_progress','awaiting_dependency','resolution_proposed','resolved','disputed','reopened','closed'}

@router.get('/citizen/grievances/{reference}/timeline')
async def timeline(reference: str, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(403, 'Forbidden')
    gid = await db.scalar(select(Grievance.id).join(Citizen, Grievance.citizen_id == Citizen.id).where(Citizen.user_id == actor.user_id, Grievance.public_reference == reference))
    if gid is None:
        raise HTTPException(404, 'Grievance not found')
    rows = (await db.execute(select(GrievanceStatusHistory.new_status, GrievanceStatusHistory.created_at).where(GrievanceStatusHistory.grievance_id == gid, GrievanceStatusHistory.new_status.in_(PUBLIC_STATES)).order_by(GrievanceStatusHistory.created_at, GrievanceStatusHistory.id).limit(200))).all()
    return [{'status': s, 'at': at} for s, at in rows]

@router.get('/workspace/notifications')
async def notifications(actor=Depends(principal), db=Depends(get_db_session), offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=100)):
    if not actor.user_id:
        raise HTTPException(403, 'Forbidden')
    citizen_ids = select(Citizen.id).where(Citizen.user_id == actor.user_id)
    owned = Notification.recipient_user_id == actor.user_id
    if actor.allows('citizen:self'):
        owned = or_(owned, and_(Notification.recipient_user_id.is_(None), Notification.citizen_id.in_(citizen_ids)))
    rows = (await db.scalars(select(Notification).where(owned, Notification.channel.in_(['in_app','email','whatsapp','sms','mock_webhook'])).order_by(Notification.created_at.desc(), Notification.id).offset(offset).limit(limit))).all()
    return [{'id': str(n.id), 'event': n.template_key, 'channel':n.channel, 'status': n.status, 'attempts':n.attempt_count, 'at': n.created_at,'reference':(n.payload or {}).get('reference'),'message':(n.payload or {}).get('message') if (n.payload or {}).get('simulated') else None,'simulated':bool((n.payload or {}).get('simulated')),'workflow_result':(n.payload or {}).get('workflow_result') if n.channel=='mock_webhook' and (n.payload or {}).get('simulated') else None} for n in rows]

@router.post('/workspace/notifications/{notification_id}/read')
async def read_notification(notification_id: str,actor=Depends(principal),db=Depends(get_db_session)):
    from uuid import UUID
    try: nid=UUID(notification_id)
    except ValueError: raise HTTPException(404,'Notification unavailable') from None
    if not actor.user_id: raise HTTPException(403,'Forbidden')
    async with db.begin():
        citizen_ids=select(Citizen.id).where(Citizen.user_id==actor.user_id)
        owned=Notification.recipient_user_id==actor.user_id
        if actor.allows('citizen:self'):
            owned=or_(owned,and_(Notification.recipient_user_id.is_(None),Notification.citizen_id.in_(citizen_ids)))
        row=await db.scalar(select(Notification).where(Notification.id==nid,owned,Notification.channel=='in_app').with_for_update())
        if not row: raise HTTPException(404,'Notification unavailable')
        row.status='read'
        return {'status':'read'}

@router.get('/officer/work-orders')
async def queue(offset: int=Query(0,ge=0), limit: int=Query(50,ge=1,le=100), actor=Depends(principal), db=Depends(get_db_session), case_id:str|None=None):
    if not actor.user_id or not capabilities(actor)['department']:
        raise HTTPException(403,'Forbidden')
    q = select(WorkOrder, Grievance.version, GrievanceCategory.responsible_department_id, Grievance.is_sensitive, Grievance.identity_hidden, GrievanceCategory.sensitive, GrievanceCategory.identity_hiding).join(Grievance, WorkOrder.grievance_id == Grievance.id).join(GrievanceCategory, Grievance.category_id == GrievanceCategory.id).where(case_filter(),scope_filter(actor,'execution:write'), or_(and_(Grievance.is_sensitive.is_(False), Grievance.identity_hidden.is_(False), GrievanceCategory.sensitive.is_(False), GrievanceCategory.identity_hiding.is_(False)), scope_filter(actor,'review:sensitive'))).order_by(WorkOrder.created_at.desc(),WorkOrder.id).offset(offset).limit(limit)
    if field_only(actor): q=q.where(WorkOrder.grievance_id.in_(assigned_cases(actor)))
    if case_id:
        from uuid import UUID
        try: cid=UUID(case_id)
        except ValueError: raise HTTPException(422,'Invalid case reference') from None
        q=q.where(WorkOrder.grievance_id==cid)
    rows = (await db.execute(q)).all()
    ids = [row[0].id for row in rows]
    prerequisite = aliased(WorkOrder)
    blocked = set((await db.scalars(select(WorkOrderDependency.work_order_id).join(prerequisite, prerequisite.id == WorkOrderDependency.depends_on_work_order_id).where(WorkOrderDependency.work_order_id.in_(ids), prerequisite.status != 'completed'))).all())
    deps=(await db.execute(select(WorkOrderDependency.work_order_id,prerequisite.id,prerequisite.status,prerequisite.due_at).join(prerequisite,prerequisite.id==WorkOrderDependency.depends_on_work_order_id).where(WorkOrderDependency.work_order_id.in_(ids)))).all()
    return [{'id':str(o.id),'grievance_id':str(o.grievance_id),'department_id':str(o.department_id),'title':o.title,'status':o.status,'due_at':o.due_at,'version':o.version,'grievance_version':v,'primary_access':actor.allows('execution:write',primary) and (not any(protection) or actor.allows('review:sensitive',primary)),'blocked':o.id in blocked,'prerequisites':[{'id':str(pid),'status':status,'due_at':due} for oid,pid,status,due in deps if oid==o.id]} for o,v,primary,*protection in rows]


from backend.app.models.registry import Department, User, UserRole, RolePermission, Permission, Assignment

def department_scope(actor, capability, column):
    return True if actor.allows(capability) else column.in_([scope for code,scope in actor.grants if code==capability and scope is not None])

@router.get('/workspace/grievances')
async def staff_grievances(mode: str=Query(...,pattern='^(officer|department)$'),offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),search:str|None=Query(None,max_length=100),state:str|None=Query(None,max_length=50),actor=Depends(principal),db=Depends(get_db_session)):
    capability='review:decide' if mode=='officer' else 'execution:write'
    if not actor.user_id or not any(code==capability for code,_ in actor.grants):
        raise HTTPException(403,'Forbidden')
    dept=GrievanceCategory.responsible_department_id
    states=('submitted','enrichment_pending','enrichment_delayed','triage','reopened','human_review','resolution_proposed','disputed') if mode=='officer' else ('assignment_pending','assigned','in_progress','awaiting_dependency')
    q=select(Grievance,Department.name,Department.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).join(Department,dept==Department.id).where(case_filter(),Grievance.status.in_(states),department_scope(actor,capability,dept),or_(and_(Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)),department_scope(actor,'review:sensitive',dept))) 
    if mode=='department' and field_only(actor): q=q.where(Grievance.id.in_(assigned_cases(actor)))
    if isinstance(search,str) and search.strip():
        term='%'+search.strip().replace('%','\\%').replace('_','\\_')+'%'
        q=q.where(or_(Grievance.public_reference.ilike(term),Department.name.ilike(term)))
    if isinstance(state,str) and state:
        q=q.where(Grievance.status==state)
    q=q.order_by(Grievance.created_at.desc(),Grievance.id).offset(offset).limit(limit)
    return [{'id':str(g.id),'reference':g.public_reference,'status':g.status,'version':g.version,'department_id':str(did),'department_name':name} for g,name,did in (await db.execute(q)).all()]

@router.get('/workspace/department-options')
async def department_options(actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not capabilities(actor)['department']:
        raise HTTPException(403,'Forbidden')
    rows=(await db.scalars(select(Department).where(Department.is_active.is_(True),department_scope(actor,'execution:write',Department.id)).order_by(Department.name))).all()
    return [{'id':str(d.id),'name':d.name} for d in rows]


from uuid import UUID
from backend.app.services.governance import context
from backend.app.services.execution import authorize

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


@router.get('/workspace/grievances/{gid}/incidents')
async def incident_relationships(gid:UUID,response:Response,mode:str=Query(...,pattern='^(officer|department)$'),actor=Depends(principal),db=Depends(get_db_session)):
    """Return only relationships between cases individually visible to this staff member.
    No identities, complaint text, coordinates or hidden member totals are returned."""
    from backend.app.models.registry import GrievanceRelation
    response.headers['Cache-Control']='no-store'
    cap='review:decide' if mode=='officer' else 'execution:write'
    if not actor.user_id or not any(code==cap for code,_ in actor.grants):
        raise HTTPException(404,'Case unavailable')
    dept=GrievanceCategory.responsible_department_id
    protected=or_(Grievance.is_sensitive.is_(True),Grievance.identity_hidden.is_(True),GrievanceCategory.sensitive.is_(True),GrievanceCategory.identity_hiding.is_(True))
    visible=select(Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(case_filter(),department_scope(actor,cap,dept),or_(~protected,department_scope(actor,'review:sensitive',dept)))
    if field_only(actor): visible=visible.where(Grievance.id.in_(assigned_cases(actor)))
    selected=(await db.execute(select(Grievance,GrievanceCategory).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(Grievance.id==gid,Grievance.id.in_(visible)))).first()
    if not selected: raise HTTPException(404,'Case unavailable')
    g,c=selected
    if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding:
        return {'selected_reference':g.public_reference,'protected':True,'members':[],'relationships':[],'limit':50}
    from backend.app.agents.incident_matching import locality_key
    eligible=visible.where(~protected,Grievance.category_id==g.category_id,locality_key(Grievance.locality_code)==locality_key(g.locality_code))
    relation=GrievanceRelation
    root=await db.scalar(select(relation.target_grievance_id).where(relation.source_grievance_id==gid,relation.relation_type=='related_incident',relation.confirmation_status.in_(['suggested','confirmed']),relation.target_grievance_id.in_(eligible)).order_by(relation.created_at,relation.id).limit(1))
    root=root or gid
    links=(await db.scalars(select(relation).where(relation.target_grievance_id==root,relation.relation_type=='related_incident',relation.confirmation_status.in_(['suggested','confirmed']),relation.source_grievance_id.in_(eligible),relation.target_grievance_id.in_(eligible)).order_by((relation.source_grievance_id==gid).desc(),relation.created_at,relation.id).limit(49))).all()
    ids={root,gid,*[x.source_grievance_id for x in links]}
    rows=(await db.scalars(select(Grievance).where(Grievance.id.in_(ids),Grievance.id.in_(eligible)).order_by(Grievance.submitted_at,Grievance.id))).all()
    refs={x.id:x.public_reference for x in rows}
    return {'selected_reference':g.public_reference,'protected':False,'members':[{'reference':x.public_reference,'status':x.status,'submitted_at':x.submitted_at,'due_at':x.due_at} for x in rows],'relationships':[{'source_reference':refs[x.source_grievance_id],'target_reference':refs[x.target_grievance_id],'confirmation_status':x.confirmation_status,'confidence':float(x.confidence) if x.confidence is not None else None} for x in links if x.source_grievance_id in refs and x.target_grievance_id in refs],'limit':50}
