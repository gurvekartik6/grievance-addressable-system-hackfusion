"""Staff queue and incident projections, scoped to authorized cases."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, or_, and_, func
from pydantic import BaseModel, ConfigDict
from typing import Literal
from sqlalchemy.orm import aliased
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import Grievance, GrievanceCategory, Department, WorkOrder, WorkOrderDependency
from backend.app.services.field_access import field_only, assigned_cases
from backend.app.services.worker_isolation import case_filter
from backend.app.api.v1.endpoints.workspaces.common import capabilities, scope_filter, department_scope

router = APIRouter()

@router.get('/officer/work-orders')
async def queue(offset: int=Query(0,ge=0), limit: int=Query(50,ge=1,le=100), actor=Depends(principal), db=Depends(get_db_session), case_id:str|None=None):
    if not actor.user_id or not any(k=='execution:write' for k,_ in actor.grants):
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
    deps=(await db.execute(select(WorkOrderDependency.work_order_id,prerequisite.id,prerequisite.status,prerequisite.due_at).join(prerequisite,prerequisite.id==WorkOrderDependency.depends_on_work_order_id).where(WorkOrderDependency.work_order_id.in_(ids)))).all()
    grouped={}
    blocked=set()
    for oid,pid,status,due in deps:
        grouped.setdefault(oid,[]).append({'id':str(pid),'status':status,'due_at':due})
        if status!='completed':blocked.add(oid)
    return [{'id':str(o.id),'grievance_id':str(o.grievance_id),'department_id':str(o.department_id),'title':o.title,'status':o.status,'due_at':o.due_at,'version':o.version,'grievance_version':v,'primary_access':actor.allows('execution:write',primary) and (not any(protection) or actor.allows('review:sensitive',primary)),'blocked':o.id in blocked,'prerequisites':grouped.get(o.id,[])} for o,v,primary,*protection in rows]

@router.get('/workspace/grievances')
async def staff_grievances(mode: str=Query(...,pattern='^(officer|department|disputes)$'),offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),search:str|None=Query(None,max_length=100),state:str|None=Query(None,max_length=50),actor=Depends(principal),db=Depends(get_db_session)):
    from .common import specialist_access
    capability='review:decide' if mode=='disputes' else 'execution:write'
    if not actor.user_id or (mode=='disputes' and not (actor.allows('intelligence:admin') or specialist_access(actor).get('reviewer'))) or (mode!='disputes' and not capabilities(actor)[mode]):
        raise HTTPException(403,'Forbidden')
    dept=GrievanceCategory.responsible_department_id
    states=('assigned','in_progress','awaiting_dependency','resolution_proposed')
    if mode=='department':
        states+=('submitted','enrichment_pending','enrichment_delayed','triage','reopened','human_review','assignment_pending','awaiting_clarification','disputed')
    if mode=='disputes':
        states=('reopened','disputed')
    from backend.app.models.registry import Assignment, CitizenDispute
    dispute=select(CitizenDispute.id).where(CitizenDispute.grievance_id==Grievance.id,CitizenDispute.status=='submitted').exists()
    assigned=select(Assignment.id).where(Assignment.grievance_id==Grievance.id,Assignment.status=='assigned',Assignment.assignee_user_id.is_not(None)).exists()
    q=select(Grievance,Department.name,Department.id,GrievanceCategory.name,dispute,assigned).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).join(Department,dept==Department.id).where(case_filter(),Grievance.status.in_(states),department_scope(actor,capability,dept),or_(and_(Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)),department_scope(actor,'review:sensitive',dept)))
    if mode=='disputes': q=q.where(dispute)
    if field_only(actor): q=q.where(Grievance.id.in_(assigned_cases(actor)))
    if isinstance(search,str) and search.strip():
        term=search.strip()
        q=q.where(or_(Grievance.public_reference.icontains(term,autoescape=True),Department.name.icontains(term,autoescape=True),GrievanceCategory.name.icontains(term,autoescape=True),Grievance.locality_code.icontains(term,autoescape=True)))
    if isinstance(state,str) and state:
        if state in ('due_today','overdue'):
            from datetime import datetime, timezone, timedelta
            now=datetime.now(timezone.utc)
            if state=='overdue': q=q.where(Grievance.due_at<now)
            else:
                ist=timezone(timedelta(hours=5,minutes=30))
                tomorrow=(now.astimezone(ist)+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
                q=q.where(Grievance.due_at>=now,Grievance.due_at<tomorrow)
        elif state=='unassigned':
            q=q.where(~assigned,Grievance.status.in_(['triage','reopened','human_review','assignment_pending','assigned','in_progress']),~dispute)
        else: q=q.where(Grievance.status==state)
    # Keep urgent work visible before pagination. Overdue cases stay first.
    from sqlalchemy import case
    from datetime import datetime, timezone, timedelta
    clock=datetime.now(timezone.utc)
    end_today=(clock.astimezone(timezone(timedelta(hours=5,minutes=30)))+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
    urgency=case((Grievance.due_at<clock,0),(Grievance.due_at<end_today,1),
                 (Grievance.priority.in_(['critical','high','urgent']),2),else_=3)
    q=q.order_by(urgency,Grievance.due_at.asc().nulls_last(),Grievance.created_at,Grievance.id).offset(offset).limit(limit)
    return [{'id':str(g.id),'reference':g.public_reference,'status':g.status,'version':g.version,'department_id':str(did),'department_name':name,'category':category,'priority':g.priority,'locality':g.locality_code,'due_at':g.due_at,'dispute':pending,'designated':designated} for g,name,did,category,pending,designated in (await db.execute(q)).all()]

@router.get('/workspace/completed-work')
async def completed_work(actor=Depends(principal),db=Depends(get_db_session)):
    """Count completed personal assignments, without expanding historical case access."""
    if not actor.user_id or not capabilities(actor)['officer']:
        raise HTTPException(403,'Forbidden')
    from backend.app.models.registry import Assignment
    dept=GrievanceCategory.responsible_department_id
    q=select(func.count(func.distinct(Grievance.id))).select_from(Grievance).join(Assignment,Assignment.grievance_id==Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(
        case_filter(),Assignment.assignee_user_id==actor.user_id,Assignment.status=='completed',
        Assignment.department_id==dept,department_scope(actor,'execution:write',dept),
        Grievance.status.in_(['resolved','closed']),
        or_(and_(Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)),department_scope(actor,'review:sensitive',dept)))
    return {'count':int(await db.scalar(q) or 0)}

@router.get('/workspace/department-options')
async def department_options(actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not capabilities(actor)['department']:
        raise HTTPException(403,'Forbidden')
    rows=(await db.scalars(select(Department).where(Department.is_active.is_(True),department_scope(actor,'execution:write',Department.id)).order_by(Department.name))).all()
    return [{'id':str(d.id),'name':d.name} for d in rows]

@router.get('/workspace/grievances/{gid}/incidents')
async def incident_relationships(gid:UUID,response:Response,mode:str=Query(...,pattern='^(officer|department)$'),actor=Depends(principal),db=Depends(get_db_session)):
    """Return only relationships between cases individually visible to this staff member.
    No identities, complaint text, coordinates or hidden member totals are returned."""
    from backend.app.models.registry import GrievanceRelation
    response.headers['Cache-Control']='no-store'
    cap='review:decide' if mode=='officer' and not field_only(actor) else 'execution:write'
    if not actor.user_id or not any(code==cap for code,_ in actor.grants):
        raise HTTPException(404,'Case unavailable')
    dept=GrievanceCategory.responsible_department_id
    protected=or_(Grievance.is_sensitive.is_(True),Grievance.identity_hidden.is_(True),GrievanceCategory.sensitive.is_(True),GrievanceCategory.identity_hiding.is_(True))
    visible=select(Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(case_filter(),department_scope(actor,cap,dept),or_(~protected,department_scope(actor,'review:sensitive',dept)))
    if field_only(actor): visible=visible.where(Grievance.id.in_(assigned_cases(actor)))
    selected=(await db.execute(select(Grievance,GrievanceCategory).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(Grievance.id==gid,Grievance.id.in_(visible)))).first()
    if not selected: raise HTTPException(404,'Case unavailable')
    g,c=selected
    from backend.app.services.incident_coordination import eligible as incident_eligible,coordination_summary
    if not incident_eligible(g,c):
        return {'selected_reference':g.public_reference,'protected':True,'members':[],'relationships':[],'limit':50}
    from backend.app.agents.incident_matching import locality_key
    eligible=visible.where(~protected,Grievance.category_id==g.category_id,locality_key(Grievance.locality_code)==locality_key(g.locality_code))
    dept_id=c.responsible_department_id
    relation=GrievanceRelation
    root=await db.scalar(select(relation.target_grievance_id).where(relation.source_grievance_id==gid,relation.relation_type=='related_incident',relation.confirmation_status.in_(['suggested','confirmed']),relation.target_grievance_id.in_(eligible)).order_by((relation.confirmation_status=='confirmed').desc(),relation.created_at,relation.id).limit(1))
    root=root or gid
    links=(await db.scalars(select(relation).where(relation.target_grievance_id==root,relation.relation_type=='related_incident',relation.confirmation_status.in_(['suggested','confirmed']),relation.source_grievance_id.in_(eligible),relation.target_grievance_id.in_(eligible)).order_by((relation.source_grievance_id==gid).desc(),(relation.confirmation_status=='confirmed').desc(),relation.created_at,relation.id).limit(49))).all()
    ids={root,gid,*[x.source_grievance_id for x in links]}
    rows=(await db.scalars(select(Grievance).where(Grievance.id.in_(ids),Grievance.id.in_(eligible)).order_by(Grievance.submitted_at,Grievance.id))).all()
    rows=[x for x in rows if incident_eligible(x,c)]
    refs={x.id:x.public_reference for x in rows}
    coordination=await coordination_summary(db,g,c,set(refs),links)
    from backend.app.models.registry import SLARecord
    sla=await db.scalar(select(SLARecord).where(SLARecord.grievance_id==gid))
    prediction=(sla.calculation_snapshot or {}).get('predictive_advisory') if sla else None
    if not isinstance(prediction,dict):prediction=None
    # Department-wide capacity is restricted to supervisors and reviewers.
    if prediction and field_only(actor):prediction={k:v for k,v in prediction.items() if k not in ('department_active_assignments','available_capacity')}
    from backend.app.services.incident_context import relationship_context
    connections = await relationship_context(db,g,c,refs)
    return {'connections':connections,'selected_reference':g.public_reference,'protected':False,'coordination':coordination,'prediction':prediction,'members':[{'reference':x.public_reference,'status':x.status,'submitted_at':x.submitted_at,'due_at':x.due_at} for x in rows],'relationships':[{'id':str(x.id),'can_decide':mode=='department' and not field_only(actor) and actor.allows('review:decide',dept_id),'source_reference':refs[x.source_grievance_id],'target_reference':refs[x.target_grievance_id],'confirmation_status':x.confirmation_status,'confidence':float(x.confidence) if x.confidence is not None else None} for x in links if x.source_grievance_id in refs and x.target_grievance_id in refs],'limit':50}


class IncidentDecision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    decision:Literal['confirmed','rejected']
    expected:Literal['suggested','confirmed']

@router.post('/workspace/grievances/{gid}/incidents/{rid}/decision')
async def incident_decision(gid:UUID,rid:UUID,data:IncidentDecision,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    from backend.app.services.incident_coordination import decide_relation
    response.headers['Cache-Control']='no-store'
    return await decide_relation(db,gid,rid,actor,data.decision,data.expected)
