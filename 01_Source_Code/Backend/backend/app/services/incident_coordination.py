"""Confirmed incident coordination without merging citizens, permissions or case states."""
from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid5, NAMESPACE_URL
from fastapi import HTTPException
from sqlalchemy import select, or_, func
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import (Grievance,GrievanceCategory,GrievanceRelation,
    GrievanceDepartment,AuditLog,Notification,WorkOrder,Assignment)
from backend.app.services.worker_isolation import case_filter
from backend.app.agents.assistance import protected_description
from backend.app.agents.incident_matching import locality_key
from backend.app.agents.locality_catalog import locality_key as normalized
from backend.app.services.field_access import field_only

OPEN_STATES=('submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification',
             'human_review','assignment_pending','assigned','in_progress','awaiting_dependency',
             'resolution_proposed','disputed','reopened')
MAX_MEMBERS=49
PROGRESS_EVENTS={'execution.order_created':'incident.work_planned',
                 'execution.order_updated':'incident.work_progress'}

def eligible(g,c):
    if not g or not c:return False
    record=c.policy_metadata if isinstance(c.policy_metadata,dict) else {}
    master=record.get('record')
    return bool(g and g.source_grievance_id is None and normalized(g.locality_code) and
        isinstance(master,dict) and master.get('sensitive')==master.get('identity_hiding')=='FALSE'
        and not (g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding
                 or protected_description(g.description)))

def compatible(a,b,c):
    return (eligible(a,c) and eligible(b,c) and a.id!=b.id
        and a.category_id==b.category_id==c.id
        and a.status in OPEN_STATES and b.status in OPEN_STATES
        and normalized(a.locality_code)==normalized(b.locality_code)
        and abs(a.submitted_at-b.submitted_at)<=timedelta(days=3))

async def decide_relation(db,gid,rid,actor,decision,expected):
    if decision not in ('confirmed','rejected') or not actor.user_id or field_only(actor):
        raise HTTPException(404,'Case unavailable')
    async with db.begin():
        rel=await db.get(GrievanceRelation,rid)
        if not rel or rel.relation_type!='related_incident' or gid not in (rel.source_grievance_id,rel.target_grievance_id):
            raise HTTPException(404,'Case unavailable')
        ids=(rel.source_grievance_id,rel.target_grievance_id)
        cases={g.id:g for g in (await db.scalars(select(Grievance).where(case_filter(),Grievance.id.in_(ids)).order_by(Grievance.id).with_for_update())).all()}
        if len(cases)!=2:raise HTTPException(404,'Case unavailable')
        member,root=(cases[x] for x in ids)
        c=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==root.category_id).with_for_update(read=True).execution_options(populate_existing=True))
        if not c or member.category_id!=c.id or not c.responsible_department_id or not actor.allows('review:decide',c.responsible_department_id):
            raise HTTPException(404,'Case unavailable')
        routes=set((await db.scalars(select(GrievanceDepartment.grievance_id).where(GrievanceDepartment.grievance_id.in_(ids),GrievanceDepartment.department_id==c.responsible_department_id,GrievanceDepartment.involvement_type=='primary'))).all())
        if routes!=set(ids) or not eligible(member,c) or not eligible(root,c):
            raise HTTPException(404,'Case unavailable')
        rel=await db.scalar(select(GrievanceRelation).where(GrievanceRelation.id==rid).with_for_update().execution_options(populate_existing=True))
        if not rel or rel.confirmation_status!=expected or expected not in ('suggested','confirmed'):
            raise HTTPException(409,'Incident relationship changed')
        if decision=='confirmed':
            if expected!='suggested' or not compatible(member,root,c):
                raise HTTPException(409,'Incident cases are no longer compatible')
            # Maintain a star, not a chain. Both cases are locked in stable ID order.
            other=await db.scalar(select(GrievanceRelation.id).where(GrievanceRelation.id!=rid,GrievanceRelation.relation_type=='related_incident',GrievanceRelation.confirmation_status=='confirmed',
                or_(GrievanceRelation.source_grievance_id.in_(ids),GrievanceRelation.target_grievance_id==member.id)).limit(1))
            count=await db.scalar(select(func.count()).select_from(GrievanceRelation).where(GrievanceRelation.target_grievance_id==root.id,GrievanceRelation.relation_type=='related_incident',GrievanceRelation.confirmation_status=='confirmed'))
            if other or count>=MAX_MEMBERS:raise HTTPException(409,'Incident group requires independent review')
        now=datetime.now(timezone.utc)
        rel.confirmation_status=decision
        rel.evidence={**(rel.evidence if isinstance(rel.evidence,dict) else {}),'decision_at':now.isoformat(),'individual_tracking_preserved':True}
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='incident.relationship_'+decision,subject_type='grievance_relation',subject_id=rid,before_snapshot={'status':expected},after_snapshot={'status':decision}))
        if decision=='confirmed' and member.citizen_id:
            await db.execute(insert(Notification).values(id=uuid5(NAMESPACE_URL,f'incident-confirmed:{rid}'),citizen_id=member.citizen_id,channel='in_app',template_key='incident.coordination_confirmed',status='pending',payload={'reference':member.public_reference}).on_conflict_do_nothing(index_elements=['id']))
        return {'confirmation_status':decision}

async def preferred_root(db,g,c):
    if not eligible(g,c):return None
    root=await db.scalar(select(Grievance).join(GrievanceRelation,GrievanceRelation.target_grievance_id==Grievance.id).where(case_filter(),GrievanceRelation.source_grievance_id==g.id,GrievanceRelation.relation_type=='related_incident',GrievanceRelation.confirmation_status=='confirmed').limit(1))
    return root.id if root and compatible(g,root,c) else None

async def publish_progress(db,event):
    """Replay-safe in-app updates, using only the recipient's own tracking reference."""
    template=PROGRESS_EVENTS.get(event.event_type)
    if not template:return
    root=await db.scalar(select(Grievance).where(Grievance.id==event.aggregate_id,case_filter()))
    c=await db.get(GrievanceCategory,root.category_id) if root else None
    if not c or not eligible(root,c) or root.status not in OPEN_STATES:return
    try: order_id=UUID(str((event.payload or {}).get('order_id')))
    except (ValueError,TypeError):return
    # A replay from an earlier assignment cycle cannot produce new incident updates.
    order=await db.scalar(select(WorkOrder.id).join(Assignment,Assignment.id==WorkOrder.assignment_id).where(
        WorkOrder.id==order_id,WorkOrder.grievance_id==root.id,WorkOrder.department_id==c.responsible_department_id,
        Assignment.grievance_id==root.id,Assignment.status=='assigned',WorkOrder.created_at>=Assignment.assigned_at))
    if not order:return
    rows=(await db.execute(select(Grievance,GrievanceRelation).join(GrievanceRelation,GrievanceRelation.source_grievance_id==Grievance.id).where(case_filter(),
        GrievanceRelation.target_grievance_id==root.id,GrievanceRelation.relation_type=='related_incident',
        GrievanceRelation.confirmation_status=='confirmed',Grievance.category_id==root.category_id,
        locality_key(Grievance.locality_code)==locality_key(root.locality_code),
        Grievance.status.in_(OPEN_STATES)).order_by(Grievance.id).limit(MAX_MEMBERS))).all()
    notices=[]
    for member,rel in rows:
        if not member.citizen_id or not compatible(member,root,c):continue
        try: confirmed=datetime.fromisoformat((rel.evidence or {})['decision_at'])
        except (KeyError,ValueError,TypeError):continue
        if confirmed.tzinfo is None or event.created_at is None or event.created_at<confirmed:continue
        nid=uuid5(NAMESPACE_URL,f'incident-progress:{event.id}:{member.id}')
        notices.append(dict(id=nid,citizen_id=member.citizen_id,channel='in_app',
            template_key=template,status='pending',payload={'reference':member.public_reference}))
    if notices:
        await db.execute(insert(Notification).values(notices).on_conflict_do_nothing(index_elements=['id']))

async def coordination_summary(db,g,c,visible_ids,links):
    """Only count currently visible confirmed cases; never share order contents."""
    if not eligible(g,c):return None
    confirmed=[x for x in links if x.confirmation_status=='confirmed' and x.source_grievance_id in visible_ids and x.target_grievance_id in visible_ids]
    if not confirmed:return None
    ids={uid for x in confirmed for uid in (x.source_grievance_id,x.target_grievance_id) if uid in visible_ids}
    if g.id not in ids:return None
    rows=(await db.execute(select(WorkOrder.status,func.count()).join(Assignment,Assignment.id==WorkOrder.assignment_id).where(
        WorkOrder.grievance_id.in_(ids),WorkOrder.department_id==c.responsible_department_id,
        Assignment.status=='assigned',Assignment.grievance_id==WorkOrder.grievance_id,
        WorkOrder.created_at>=Assignment.assigned_at).group_by(WorkOrder.status))).all()
    counts=dict(rows)
    return {'visible_confirmed_cases':len(ids),'active_orders':sum(counts.get(s,0) for s in ('created','in_progress')),
            'completed_orders':counts.get('completed',0),'individual_resolution_required':True}
