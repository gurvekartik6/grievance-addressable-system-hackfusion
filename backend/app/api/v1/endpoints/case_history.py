"""Role-aware, privacy-filtered case activity history."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, or_
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import GrievanceDraft, Citizen, GrievanceStatusHistory, AuditLog, Assignment, HumanReview, IdempotencyRecord, Department, User, GrievanceDepartment, WorkOrder, EvidenceRecord, ResolutionRecord, GrievanceCategory, Notification
from backend.app.services.governance import context
from backend.app.services.field_access import field_only
router=APIRouter()
PUBLIC_STATES={'submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification','human_review','assignment_pending','assigned','in_progress','awaiting_dependency','resolution_proposed','resolved','disputed','reopened','closed'}

@router.get('/workspace/grievances/{gid}/history')
async def case_history(gid:UUID,response:Response,offset:int=Query(0,ge=0,le=100000),limit:int=Query(50,ge=1,le=100),actor=Depends(principal),db=Depends(get_db_session)):
    response.headers['Cache-Control']='no-store, private'
    if not actor.user_id: raise HTTPException(404,'Case unavailable')
    g,c,d=await context(db,gid)
    protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)
    citizen=actor.allows('citizen:self')
    admin=actor.allows('intelligence:admin') and not field_only(actor)
    transfer_records=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope=='civic:jurisdiction_transfer',IdempotencyRecord.resource_type=='grievance',IdempotencyRecord.resource_id==gid).order_by(IdempotencyRecord.created_at,IdempotencyRecord.id))).all() if not citizen else []
    owner_user_id=await db.scalar(select(Citizen.user_id).where(Citizen.id==g.citizen_id)) if g.citizen_id else None
    historical_only=False
    if citizen:
        owner=owner_user_id
        if owner!=actor.user_id: raise HTTPException(404,'Case unavailable')
    else:
        scoped_departments={scope for code,scope in actor.grants if code in ('review:decide','execution:write') and scope is not None}
        supporting_access=bool(scoped_departments and await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.department_id.in_(scoped_departments),GrievanceDepartment.involvement_type=='supporting',GrievanceDepartment.confirmation_status.in_(['suggested','confirmed'])).limit(1)))
        current_access=admin or actor.allows('review:decide',d) or actor.allows('execution:write',d) or supporting_access
        sensitive_access=admin or actor.allows('review:sensitive',d) or any(actor.allows('review:sensitive',dep) for dep in scoped_departments)
        historical_access=False
        if not current_access and not field_only(actor):
            for transfer in transfer_records:
                if transfer.status!='accepted':continue
                snap=transfer.response_snapshot if isinstance(transfer.response_snapshot,dict) else {}
                if any(actor.allows(cap,UUID(str(snap[key]))) for key in ('source_department','target_department') if snap.get(key) for cap in ('review:decide','execution:write')):
                    historical_access=True;break
        if not (current_access or historical_access): raise HTTPException(404,'Case unavailable')
        historical_only=bool(historical_access and not current_access)
        if protected and not sensitive_access: raise HTTPException(404,'Case unavailable')
        if field_only(actor) and not await db.scalar(select(Assignment.id).where(Assignment.grievance_id==gid,Assignment.assignee_user_id==actor.user_id,Assignment.status=='assigned').limit(1)):
            raise HTTPException(404,'Case unavailable')
    def dept_allowed(value):
        if admin:return True
        try: dep=UUID(str(value))
        except (ValueError,TypeError):return False
        return actor.allows('execution:write',dep) or actor.allows('review:decide',dep)
    events=[];uids=set();dids=set();category_ids=set()
    if citizen:
        submitted_by='You'
    elif protected and not sensitive_access:
        submitted_by='Protected citizen'
    else:
        submitted_by=await db.scalar(select(Citizen.full_name).where(Citizen.id==g.citizen_id)) if g.citizen_id else None
        submitted_by=submitted_by or 'Citizen'
    current_department=await db.scalar(select(Department.name).where(Department.id==d)) if d else None
    current_department=current_department or 'Department'
    original_department=current_department
    if transfer_records:
        first_snapshot=transfer_records[0].response_snapshot if isinstance(transfer_records[0].response_snapshot,dict) else {}
        if first_snapshot.get('source_department'):
            try:
                original=await db.get(Department,UUID(str(first_snapshot['source_department'])))
                if original:original_department=original.name
            except ValueError:pass
    if not historical_only:
        events.append({'id':'case-submitted:'+str(gid),'type':'case_submitted','at':g.submitted_at or g.created_at,'submitted_by':submitted_by,'original_department':original_department,'current_department':current_department})
    history=(await db.scalars(select(GrievanceStatusHistory).where(GrievanceStatusHistory.grievance_id==gid,*([GrievanceStatusHistory.new_status.in_(PUBLIC_STATES)] if citizen else [])).order_by(GrievanceStatusHistory.created_at,GrievanceStatusHistory.id))).all()
    if historical_only:history=[]
    for row in history:
        if row.changed_by_user_id:uids.add(row.changed_by_user_id)
        events.append({'id':'status:'+str(row.id),'type':'status_changed','at':row.created_at,'status':row.new_status,'previous_status':row.previous_status,'actor_id':None if citizen else str(row.changed_by_user_id) if row.changed_by_user_id else None,'reason':None if citizen else row.reason})
    if not historical_only and (owner_user_id or g.citizen_id):
        owner_filter=[Notification.recipient_user_id==owner_user_id] if owner_user_id else []
        owner_filter.append(Notification.citizen_id==g.citizen_id)
        notices=(await db.scalars(select(Notification).where(or_(*owner_filter)).order_by(Notification.created_at.desc(),Notification.id.desc()).limit(200))).all()
        for notice in notices:
            payload=notice.payload if isinstance(notice.payload,dict) else {}
            matches_id=payload.get('grievance_id')==str(gid)
            matches_reference=bool(g.public_reference) and payload.get('reference')==g.public_reference
            if not (matches_id or matches_reference):continue
            events.append({'id':'notification:'+str(notice.id),'type':'notification','at':notice.sent_at or notice.scheduled_at,'channel':notice.channel,'delivery_status':notice.status,'attempts':notice.attempt_count,'sent_at':notice.sent_at})
    resolution=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
    if resolution and not historical_only:
        if resolution.resolved_by_user_id and not citizen:uids.add(resolution.resolved_by_user_id)
        events.append({'id':'resolution:'+str(resolution.id),'type':'resolution','at':resolution.resolved_at,'status':'recorded','summary':resolution.resolution_summary if citizen or not protected else None,'actor_id':None if citizen else str(resolution.resolved_by_user_id) if resolution.resolved_by_user_id else None})
    evidence=(await db.scalars(select(EvidenceRecord).where(EvidenceRecord.subject_type=='grievance',EvidenceRecord.subject_id==gid).order_by(EvidenceRecord.created_at,EvidenceRecord.id))).all()
    for item in (evidence if not historical_only else []):
        if item.verified_by_user_id and not citizen:uids.add(item.verified_by_user_id)
        events.append({'id':'evidence:'+str(item.id),'type':'evidence','at':item.created_at,'evidence_type':item.evidence_type,'source_type':item.source_type,'verification_status':item.verification_status,'verified_at':item.verified_at,'actor_id':None if citizen else str(item.verified_by_user_id) if item.verified_by_user_id else None})
    if not citizen and not historical_only:
        orders=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid).order_by(WorkOrder.created_at,WorkOrder.id))).all()
        assignment_ids={order.assignment_id for order in orders if order.assignment_id}
        assignments_by_id={a.id:a for a in (await db.scalars(select(Assignment).where(Assignment.id.in_(assignment_ids)))).all()} if assignment_ids else {}
        for order in orders:
            if not dept_allowed(order.department_id):continue
            dids.add(order.department_id)
            assignment=assignments_by_id.get(order.assignment_id)
            if assignment and assignment.assignee_user_id:uids.add(assignment.assignee_user_id)
            events.append({'id':'work-order:'+str(order.id),'type':'work_order','at':order.created_at,'status':order.status,'department_id':str(order.department_id),'title':order.title,'assignee_id':str(assignment.assignee_user_id) if assignment and assignment.assignee_user_id else None,'completed_at':order.completed_at})
    if not citizen:
        logs=(await db.scalars(select(AuditLog).where(AuditLog.subject_type=='grievance',AuditLog.subject_id==gid).order_by(AuditLog.created_at,AuditLog.id))).all()
        for row in logs:
            before=row.before_snapshot if isinstance(row.before_snapshot,dict) else {};after=row.after_snapshot if isinstance(row.after_snapshot,dict) else {}
            if historical_only and not row.action.startswith('jurisdiction.'):continue
            scopes=[v for snap in (before,after) for k,v in snap.items() if k in ('department_id','requesting_department_id','source_department','target_department','department') and v]
            if scopes and not any(dept_allowed(v) for v in scopes):continue
            if row.actor_user_id:uids.add(row.actor_user_id)
            details={}
            if row.action.startswith('jurisdiction.'):
                for key in ('transfer_id','target_category','department','version','deadline_not_extended'):
                    if key in after:details[key]=after[key]
            elif row.action.startswith('execution.support_'):
                details={k:after[k] for k in ('department_id','requesting_department_id','justification','required_action','version') if k in after}
                for key in ('department_id','requesting_department_id'):
                    if after.get(key):
                        try:dids.add(UUID(str(after[key])))
                        except ValueError:pass
            events.append({'id':'audit:'+str(row.id),'type':row.action,'at':row.created_at,'actor_id':str(row.actor_user_id) if row.actor_user_id else None,'details':details,'correlation_id':row.correlation_id})
        assignments=(await db.scalars(select(Assignment).where(Assignment.grievance_id==gid).order_by(Assignment.assigned_at,Assignment.id))).all()
        for row in (assignments if not historical_only else []):
            if not dept_allowed(row.department_id):continue
            dids.add(row.department_id)
            for uid in (row.assignee_user_id,row.assigned_by_user_id):
                if uid:uids.add(uid)
            events.append({'id':'assignment:'+str(row.id),'type':'assignment','at':row.assigned_at,'status':row.status,'department_id':str(row.department_id),'assignee_id':str(row.assignee_user_id) if row.assignee_user_id else None,'assigned_by_id':str(row.assigned_by_user_id) if row.assigned_by_user_id else None,'reason':row.assignment_reason,'accepted_at':row.accepted_at,'completed_at':row.completed_at})
        routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid).order_by(GrievanceDepartment.created_at,GrievanceDepartment.id))).all()
        for route in (routes if not historical_only else []):
            if dept_allowed(route.department_id):
                dids.add(route.department_id)
                events.append({'id':'route:'+str(route.id),'type':'support_route' if route.involvement_type=='supporting' else 'primary_route','at':route.created_at,'status':route.confirmation_status,'department_id':str(route.department_id)})
        if not historical_only and (admin or actor.allows('review:decide',d)):
            reviews=(await db.scalars(select(HumanReview).where(HumanReview.subject_type=='grievance',HumanReview.subject_id==gid).order_by(HumanReview.created_at,HumanReview.id))).all()
            for row in reviews:
                if row.assigned_reviewer_id:uids.add(row.assigned_reviewer_id)
                events.append({'id':'review:'+str(row.id),'type':'review','at':row.reviewed_at or row.created_at,'review_type':row.review_type,'status':row.status,'decision':row.decision,'reason':row.decision_reason,'reviewer_id':str(row.assigned_reviewer_id) if row.assigned_reviewer_id else None})
        transfers=transfer_records
        for row in transfers:
            snap=row.response_snapshot if isinstance(row.response_snapshot,dict) else {}
            if not (dept_allowed(snap.get('source_department')) or dept_allowed(snap.get('target_department'))):continue
            for key in ('source_category','target_category'):
                if snap.get(key):
                    try:category_ids.add(UUID(str(snap[key])))
                    except ValueError:pass
            for key in ('source_department','target_department'):
                if snap.get(key):
                    try:dids.add(UUID(str(snap[key])))
                    except ValueError:pass
            if snap.get('requested_by'):
                try:uids.add(UUID(str(snap['requested_by'])))
                except ValueError:pass
            events.append({'id':'transfer:'+str(row.id),'type':'jurisdiction_transfer','at':row.created_at,'status':row.status,'source_category_id':snap.get('source_category'),'source_department_id':snap.get('source_department'),'target_category_id':snap.get('target_category'),'target_department_id':snap.get('target_department'),'requested_by_id':snap.get('requested_by'),'reason':snap.get('reason'),'expires_at':row.expires_at})
        names={u.id:u.display_name for u in (await db.scalars(select(User).where(User.id.in_(uids)))).all()} if uids else {}
        departments={x.id:x.name for x in (await db.scalars(select(Department).where(Department.id.in_(dids)))).all()} if dids else {}
        categories={x.id:x.name for x in (await db.scalars(select(GrievanceCategory).where(GrievanceCategory.id.in_(category_ids)))).all()} if category_ids else {}
        for event in events:
            uid=event.pop('actor_id',None)
            if uid:
                try:event['actor']=names.get(UUID(uid),'Staff member')
                except ValueError:event['actor']='Staff member'
            for key in ('source_category_id','target_category_id'):
                value=event.get(key)
                if value:
                    try:event[key.replace('_id','')]=categories.get(UUID(str(value)),'Category')
                    except ValueError:event[key.replace('_id','')]='Category'
            detail=event.get('details')
            if isinstance(detail,dict):
                for source,target in (('department_id','department'),('requesting_department_id','requesting_department')):
                    value=detail.get(source)
                    if value:
                        try:detail[target]=departments.get(UUID(str(value)),'Department')
                        except ValueError:detail[target]='Department'
            for key in ('source_department_id','target_department_id','department_id'):
                value=event.get(key)
                if value:
                    try:event[key.replace('_id','')]=departments.get(UUID(str(value)),'Department')
                    except ValueError:event[key.replace('_id','')]='Department'
            for key in ('assignee_id','assigned_by_id','reviewer_id','requested_by_id'):
                value=event.get(key)
                if value:
                    try:event[key.replace('_id','')]=names.get(UUID(str(value)),'Staff member')
                    except ValueError:event[key.replace('_id','')]='Staff member'
    events.sort(key=lambda x:(x['at'] or g.created_at,x['id']))
    return {'reference':g.public_reference,'status':g.status,'protected':protected if not citizen else None,'total':len(events),'offset':offset,'limit':limit,'events':events[offset:offset+limit]}


@router.get('/workspace/helpdesk/activity')
async def helpdesk_activity(response:Response,offset:int=Query(0,ge=0,le=100000),limit:int=Query(50,ge=1,le=100),actor=Depends(principal),db=Depends(get_db_session)):
    response.headers['Cache-Control']='no-store, private'
    admin=bool(actor.user_id and actor.allows('intelligence:admin') and not field_only(actor))
    helper=bool(actor.user_id and actor.allows('helpdesk:assist') and not field_only(actor))
    if not (admin or helper):raise HTTPException(403,'Helpdesk activity permission required')
    q=select(AuditLog).where(AuditLog.action.in_(['assisted.consent_issued','assisted.consent_revoked','assisted.draft_created']))
    if helper and not admin:q=q.where(AuditLog.actor_user_id==actor.user_id)
    rows=(await db.scalars(q.order_by(AuditLog.created_at.desc(),AuditLog.id.desc()).offset(offset).limit(limit))).all()
    ids={row.actor_user_id for row in rows if row.actor_user_id}
    names={u.id:u.display_name for u in (await db.scalars(select(User).where(User.id.in_(ids)))).all()} if ids else {}
    draft_ids={row.subject_id for row in rows if row.action=='assisted.draft_created' and row.subject_id}
    drafts={draft.id:draft for draft in (await db.scalars(select(GrievanceDraft).where(GrievanceDraft.id.in_(draft_ids)))).all()} if draft_ids else {}
    category_ids=set()
    for draft in drafts.values():
        payload=draft.draft_payload if isinstance(draft.draft_payload,dict) else {}
        fields=payload.get('fields') if isinstance(payload.get('fields'),dict) else {}
        try:
            if fields.get('category_candidate'):category_ids.add(UUID(str(fields['category_candidate'])))
        except ValueError:pass
    categories={row.id:row for row in (await db.scalars(select(GrievanceCategory).where(GrievanceCategory.id.in_(category_ids)))).all()} if category_ids else {}
    department_ids={row.responsible_department_id for row in categories.values() if row.responsible_department_id}
    departments={row.id:row.name for row in (await db.scalars(select(Department).where(Department.id.in_(department_ids)))).all()} if department_ids else {}
    items=[]
    for row in rows:
        draft=drafts.get(row.subject_id) if row.action=='assisted.draft_created' else None
        payload=draft.draft_payload if draft and isinstance(draft.draft_payload,dict) else {}
        fields=payload.get('fields') if isinstance(payload.get('fields'),dict) else {}
        try:category=categories.get(UUID(str(fields.get('category_candidate')))) if fields.get('category_candidate') else None
        except ValueError:category=None
        status=draft.draft_status if draft else None
        submitted=status=='submitted'
        items.append({'id':str(row.id),'activity':{'assisted.draft_created':'draft_prepared','assisted.consent_issued':'consent_issued','assisted.consent_revoked':'consent_revoked'}[row.action],
            'at':row.created_at,'operator':names.get(row.actor_user_id) if row.action=='assisted.draft_created' else None,
            'consent_status':'revoked' if row.action=='assisted.consent_revoked' else 'verified' if row.action=='assisted.draft_created' else 'issued',
            'consent_verified':row.action!='assisted.consent_revoked','category':category.name if category else None,
            'destination_department':departments.get(category.responsible_department_id) if category and category.responsible_department_id else None,
            'draft_status':status,'citizen_reviewed':submitted,'submission_authorized':submitted})
    return {'items':items,'offset':offset,'limit':limit}
