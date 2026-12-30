"""Bounded citizen assistance, public-infrastructure evidence and governed jurisdiction transfer."""
import asyncio
from contextlib import nullcontext
import base64
import hmac
import secrets
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from uuid import UUID,uuid4
from fastapi import HTTPException
from sqlalchemy import select,func,or_,text,cast,String
from backend.app.models.registry import (User,Citizen,UserRole,RolePermission,Permission,IdempotencyRecord,
    Grievance,GrievanceCategory,Department,GrievanceDepartment,Assignment,WorkOrder,HumanReview,
    GrievanceRelation,WorkflowExecution,SLARecord,AuditLog,Notification,EvidenceRecord,OutboxEvent,GrievanceStatusHistory)
from backend.app.services.worker_isolation import case_filter,staff_filter
from backend.app.services.field_access import field_only,require_assigned
from backend.app.services.governance import context,active_policy
from backend.app.services.citizen_service import CitizenService
from backend.app.agents.assistance import protected_description,rank_imported_categories
from backend.app.services.photo_evidence import sanitize_photo
from backend.app.core.rate_limits import take_quota

CONSENT='civic:assisted_consent'
TRANSFER='civic:jurisdiction_transfer'
def now():return datetime.now(timezone.utc)
def fail(status=409,message='Case state or version conflict'):raise HTTPException(status,message)
def citizen(actor):
    if not actor.user_id or not actor.allows('citizen:self'):fail(403,'Permission denied')
def helper(actor):
    if not actor.user_id or not (actor.allows('intelligence:admin') or actor.allows('helpdesk:assist')) or field_only(actor):fail(403,'Permission denied')
def reviewer(actor,department):
    if not actor.user_id or field_only(actor) or not actor.allows('review:decide',department):fail(403,'Permission denied')
def category_ordinary(c):
    metadata=c.policy_metadata
    if metadata is not None and not isinstance(metadata,dict):return False
    if isinstance(metadata,dict) and 'record' in metadata:
        record=metadata['record']
        if not isinstance(record,dict) or record.get('sensitive')!='FALSE' or record.get('identity_hiding')!='FALSE':return False
    return not (c.sensitive or c.identity_hiding)

def ordinary(g,c):
    return category_ordinary(c) and not (g.is_sensitive or g.identity_hidden or protected_description(g.description))
def audit(db,actor,action,kind,uid,before=None,after=None):
    db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action=action,subject_type=kind,subject_id=uid,before_snapshot=before or {},after_snapshot=after or {}))
async def serialize(db,key):
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':key})
def active_citizen_ids():
    return select(User.id).join(UserRole,UserRole.user_id==User.id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(
        User.is_active.is_(True),User.is_service_account.is_(False),staff_filter(User.id),Permission.code=='citizen:self',UserRole.scope_department_id.is_(None))

async def active_citizen(db,uid):
    return await db.scalar(active_citizen_ids().where(User.id==uid).limit(1))

async def issue_consent(db,actor):
    citizen(actor);await take_quota(str(actor.user_id),'assisted_consent',5)
    async with db.begin():
        await serialize(db,'assisted:'+str(actor.user_id))
        old=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope==CONSENT,IdempotencyRecord.resource_id==actor.user_id,IdempotencyRecord.status=='pending').with_for_update())).all()
        for row in old:row.status='revoked'
        code=secrets.token_urlsafe(24);digest=sha256(code.encode()).hexdigest();expiry=now()+timedelta(minutes=10)
        db.add(IdempotencyRecord(scope=CONSENT,idempotency_key=digest,request_hash=digest,status='pending',resource_type='user',resource_id=actor.user_id,expires_at=expiry,response_snapshot={}))
        audit(db,actor,'assisted.consent_issued','user',actor.user_id)
        return {'code':code,'expires_at':expiry}

async def revoke_consent(db,actor):
    citizen(actor)
    async with db.begin():
        await serialize(db,'assisted:'+str(actor.user_id))
        rows=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope==CONSENT,IdempotencyRecord.resource_id==actor.user_id,IdempotencyRecord.status=='pending').with_for_update())).all()
        for row in rows:row.status='revoked'
        audit(db,actor,'assisted.consent_revoked','user',actor.user_id)
        return {'status':'revoked'}

async def assisted_create(db,actor,code,data):
    helper(actor);await take_quota(str(actor.user_id),'assisted_create',8)
    digest=sha256(code.encode()).hexdigest()
    async with db.begin():
        record=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==CONSENT,IdempotencyRecord.idempotency_key==digest))
        if not record or not record.resource_id:fail(422,'Consent unavailable or expired')
        uid=record.resource_id
        await serialize(db,'assisted:'+str(uid))
        record=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.id==record.id).with_for_update().execution_options(populate_existing=True))
        if not record or record.status!='pending' or not record.expires_at or record.expires_at<=now() or uid==actor.user_id or not await active_citizen(db,uid):fail(422,'Consent unavailable or expired')
        if data.transcript is not None or not data.draft_fields.description or not data.draft_fields.locality_reference:fail(422,'Required grievance fields missing')
        if protected_description(data.draft_fields.description):fail(422,'Continue securely in the portal')
        category=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==data.draft_fields.category_candidate).with_for_update(read=True)) if data.draft_fields.category_candidate else None
        if not category or category.sensitive or category.identity_hiding or not category.responsible_department_id:fail(422,'Continue securely in the portal')
        if not category_ordinary(category):fail(422,'Continue securely in the portal')
        if category.sla_days is None:fail(409,'SLA configuration unavailable')
        dept=await db.scalar(select(Department).where(Department.id==category.responsible_department_id).with_for_update(read=True))
        if not dept or not dept.is_active:fail(409,'Department unavailable')
        draft=await CitizenService(db,uid).create_draft(data,transaction=False)
        record.status='completed';record.response_snapshot={'draft_id':draft['draft_id']}
        audit(db,actor,'assisted.draft_created','grievance_draft',UUID(draft['draft_id']),after={'consent_verified':True,'submission_authorized':False})
        db.add(Notification(recipient_user_id=uid,channel='in_app',template_key='assisted.draft_ready',status='pending',payload={}))
        return {'status':'draft_ready'}

async def evidence_case(db,gid,actor,write=False):
    g,c,d=await context(db,gid)
    c=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==c.id).with_for_update(read=True).execution_options(populate_existing=True))
    if not c or c.responsible_department_id!=d:fail()
    owner=await db.scalar(select(Citizen.user_id).where(Citizen.id==g.citizen_id)) if g.citizen_id else None
    own=actor.user_id is not None and owner==actor.user_id and actor.allows('citizen:self')
    if write and not own:fail(404)
    if not own:
        if not actor.user_id or not (actor.allows('review:decide',d) or actor.allows('execution:write',d)):fail(404)
        await require_assigned(db,actor,gid)
    if not ordinary(g,c):fail(403,'Photos unavailable for protected cases')
    return g,c,own

async def add_evidence(db,gid,actor,data,*,transaction=True):
    citizen(actor);await take_quota(str(actor.user_id),'citizen_evidence',10)
    # Validate and authorize before expensive decoding; recheck under case lock.
    async with (db.begin() if transaction else nullcontext()):await evidence_case(db,gid,actor,True)
    photo=None
    if data.photo:
        try:photo=await asyncio.wait_for(asyncio.to_thread(sanitize_photo,data.photo),timeout=8)
        except (ValueError,TimeoutError):fail(422,'Invalid photo evidence')
    async with (db.begin() if transaction else nullcontext()):
        g,c,_=await evidence_case(db,gid,actor,True)
        if g.status in ('closed','resolved','disputed','resolution_proposed'):fail()
        changed=False
        location=dict(g.location_data) if isinstance(g.location_data,dict) else {}
        if data.latitude is not None:
            point={'latitude':round(data.latitude,3),'longitude':round(data.longitude,3),'landmark':data.landmark,'precision':'approximate','source':'citizen_reported'}
            if location.get('citizen_evidence')!=point:
                location['citizen_evidence']=point;g.location_data=location;g.location_precision='approximate';changed=True
        elif data.landmark:
            previous=location.get('citizen_evidence')
            point=dict(previous) if isinstance(previous,dict) else {}
            point.update({'landmark':data.landmark,'source':'citizen_reported'})
            if location.get('citizen_evidence')!=point:location['citizen_evidence']=point;g.location_data=location;changed=True
        if photo:
            encoded,digest=photo
            q=select(EvidenceRecord).where(EvidenceRecord.subject_type=='grievance',EvidenceRecord.subject_id==gid,EvidenceRecord.evidence_type=='citizen_photo',EvidenceRecord.source_type=='CITIZEN_UPLOAD',EvidenceRecord.provenance['attachment_id'].astext.is_(None))
            existing=await db.scalar(q.with_only_columns(EvidenceRecord.id).where(EvidenceRecord.content_hash==digest).limit(1))
            if not existing:
                count=await db.scalar(select(func.count()).select_from(q.with_only_columns(EvidenceRecord.id).subquery()))
                if count>=3:fail(409,'Citizen photo limit reached')
                db.add(EvidenceRecord(subject_type='grievance',subject_id=gid,evidence_type='citizen_photo',source_type='CITIZEN_UPLOAD',content_hash=digest,summary='Citizen-reported public infrastructure photo; unverified.',provenance={'image_base64':encoded},verification_status='unverified'))
                changed=True
        if changed:audit(db,actor,'citizen.evidence_added','grievance',gid,after={'photo_added':bool(photo),'location_added':data.latitude is not None or bool(data.landmark)})
        return {'status':'saved'}

async def evidence_view(db,gid,actor,photo_id=None):
    async with db.begin():
        g,c,own=await evidence_case(db,gid,actor)
        q=select(EvidenceRecord).where(EvidenceRecord.subject_type=='grievance',EvidenceRecord.subject_id==gid,EvidenceRecord.evidence_type=='citizen_photo',EvidenceRecord.source_type=='CITIZEN_UPLOAD')
        if photo_id:
            row=await db.scalar(q.where(EvidenceRecord.id==photo_id))
            if not row:
                from backend.app.models.registry import GrievanceAttachment
                attachment = await db.scalar(select(GrievanceAttachment).where(
                    GrievanceAttachment.id == photo_id,
                    GrievanceAttachment.grievance_id == gid,
                    GrievanceAttachment.processing_status.in_(['pending','available']),
                ))
                if not attachment: fail(404)
                from backend.app.infrastructure import object_storage
                url = await asyncio.to_thread(object_storage.download_url, attachment.object_key)
                return {'image_url': url, 'verification': 'unverified'}
            if not isinstance(row.provenance,dict):fail(404)
            encoded=row.provenance.get('image_base64')
            try:valid=isinstance(encoded,str) and len(encoded)<=200000 and hmac.compare_digest(sha256(base64.b64decode(encoded,validate=True)).hexdigest(),row.content_hash or '')
            except (ValueError,TypeError):valid=False
            if not valid:fail(404)
            return {'image_base64':encoded}
        # Metadata reads must not fetch the potentially large photo JSON bodies.
        rows=(await db.scalars(q.with_only_columns(EvidenceRecord.id).order_by(EvidenceRecord.created_at,EvidenceRecord.id).limit(3))).all()
        from backend.app.models.registry import GrievanceAttachment
        attachment_ids = (await db.scalars(select(GrievanceAttachment.id).where(
            GrievanceAttachment.grievance_id == gid,
            GrievanceAttachment.processing_status.in_(['pending','available']),
        ).order_by(GrievanceAttachment.created_at, GrievanceAttachment.id).limit(3))).all()
        location=(g.location_data or {}).get('citizen_evidence') if isinstance(g.location_data,dict) else None
        if not isinstance(location,dict):location=None
        else:location={k:location[k] for k in ('latitude','longitude','landmark','precision','source') if k in location}
        return {'location':location,'photos':[{'id':str(x),'verification':'unverified'} for x in rows] + [{'id':str(x),'verification':'unverified'} for x in attachment_ids],'can_edit':own and g.status not in ('closed','resolved','disputed','resolution_proposed'),'checklist':{'landmark':bool(location and location.get('landmark')),'approximate_location':bool(location and location.get('latitude') is not None),'photo':bool(rows or attachment_ids)}}

async def transferable(db,g,c,d):
    current=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==c.id).with_for_update(read=True).execution_options(populate_existing=True))
    if not current or current.responsible_department_id!=d:fail()
    c=current
    if g.status!='triage' or not ordinary(g,c) or g.source_grievance_id is not None:fail(409,'Transfer requires an ordinary unassigned triage case')
    blocked=or_(
        select(Assignment.id).where(Assignment.grievance_id==g.id).exists(),
        select(WorkOrder.id).where(WorkOrder.grievance_id==g.id).exists(),
        select(HumanReview.id).where(HumanReview.subject_id==g.id).exists(),
    )
    if await db.scalar(select(blocked)):
        fail(409,'Transfer requires an ordinary unassigned triage case')
    if await db.scalar(select(WorkflowExecution.id).where(WorkflowExecution.subject_type=='grievance',WorkflowExecution.subject_id==g.id,WorkflowExecution.status.in_(['pending','running','paused'])).limit(1)):fail()
    if await db.scalar(select(GrievanceRelation.id).where(or_(GrievanceRelation.source_grievance_id==g.id,GrievanceRelation.target_grievance_id==g.id),GrievanceRelation.confirmation_status=='confirmed').limit(1)):fail(409,'Incident group requires independent review')
    routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==g.id).with_for_update())).all()
    if len(routes)!=1 or routes[0].department_id!=d or routes[0].involvement_type!='primary':fail()
    return routes[0]

async def targets(db,g,c,d):
    rows=(await db.execute(select(GrievanceCategory,Department.name).join(Department,Department.id==GrievanceCategory.responsible_department_id).where(Department.is_active.is_(True),Department.id!=d,GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False),GrievanceCategory.sla_days.is_not(None)).order_by(GrievanceCategory.code).limit(500))).all()
    rows=[(cat,name) for cat,name in rows if category_ordinary(cat)]
    ranked=rank_imported_categories(g.description,{str(cat.id):cat for cat,_ in rows})
    return [{'id':str(cat.id),'name':cat.name,'department':name,'recommended':str(cat.id) in ranked} for cat,name in rows]

async def transfer_options(db,gid,actor):
    async with db.begin():
        g,c,d=await context(db,gid);reviewer(actor,d);await transferable(db,g,c,d)
        return {'version':g.version,'options':await targets(db,g,c,d)}

async def request_transfer(db,gid,actor,data):
    await take_quota(str(actor.user_id),'jurisdiction_transfer',10)
    async with db.begin():
        g,c,d=await context(db,gid);reviewer(actor,d);await transferable(db,g,c,d)
        if g.version!=data.version:fail()
        target=await db.get(GrievanceCategory,data.category_id)
        if not target or target.sensitive or target.identity_hiding or not target.responsible_department_id or target.responsible_department_id==d:fail(422,'Category unavailable')
        dep=await db.get(Department,target.responsible_department_id)
        if not dep or not dep.is_active:fail(409,'Department unavailable')
        policy=await active_policy(db,target.id)
        from backend.app.domain.policy import supported
        if not supported(policy.rules) or not ordinary(g,target) or target.sla_days is None:fail(409,'Policy unavailable or ambiguous')
        existing=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==TRANSFER,IdempotencyRecord.resource_id==gid,IdempotencyRecord.status=='pending').with_for_update())
        if existing:
            old=existing.response_snapshot
            if not isinstance(old,dict):fail()
            if existing.expires_at and existing.expires_at>now() and old.get('version')==g.version:
                if old.get('target_category')==str(target.id) and old.get('requested_by')==str(actor.user_id) and old.get('reason')==data.reason:return {'status':'pending','id':str(existing.id)}
                fail()
            existing.status='expired'
        rid=uuid4()
        db.add(IdempotencyRecord(id=rid,scope=TRANSFER,idempotency_key=str(rid),request_hash=sha256(str(rid).encode()).hexdigest(),resource_type='grievance',resource_id=gid,status='pending',expires_at=now()+timedelta(days=2),response_snapshot={'version':g.version,'source_category':str(c.id),'source_department':str(d),'target_category':str(target.id),'target_department':str(dep.id),'requested_by':str(actor.user_id),'reason':data.reason}))
        audit(db,actor,'jurisdiction.requested','grievance',gid,after={'transfer_id':str(rid),'target_category':str(target.id)})
        await notify_receiving_reviewers(db,dep.id,actor.user_id)
        return {'status':'pending','id':str(rid)}

def scoped(actor,department):
    try:return bool(actor.user_id and not field_only(actor) and actor.allows('review:decide',UUID(department)))
    except (ValueError,TypeError,AttributeError):return False

async def transfer_list(db,actor,offset):
    if not actor.user_id or field_only(actor) or not any(code=='review:decide' for code,_ in actor.grants):fail(403)
    q=select(IdempotencyRecord,Grievance).join(Grievance,IdempotencyRecord.resource_id==Grievance.id).where(case_filter(),IdempotencyRecord.scope==TRANSFER,IdempotencyRecord.status=='pending',IdempotencyRecord.expires_at>now(),Grievance.status=='triage',IdempotencyRecord.response_snapshot['version'].astext==cast(Grievance.version,String),IdempotencyRecord.response_snapshot['source_category'].astext==cast(Grievance.category_id,String))
    if not actor.allows('review:decide'):
        scopes=[str(d) for cap,d in actor.grants if cap=='review:decide' and d]
        q=q.where(or_(IdempotencyRecord.response_snapshot['source_department'].astext.in_(scopes),IdempotencyRecord.response_snapshot['target_department'].astext.in_(scopes)))
    result=[]
    for row,g in (await db.execute(q.order_by(IdempotencyRecord.created_at.desc(),IdempotencyRecord.id).offset(offset).limit(30))).all():
        v=row.response_snapshot
        c=await db.get(GrievanceCategory,g.category_id)
        if not c or not isinstance(v,dict) or not ordinary(g,c) or str(c.id)!=v.get('source_category') or g.version!=v.get('version') or g.status!='triage':continue
        source=scoped(actor,v.get('source_department'));target=scoped(actor,v.get('target_department'))
        if not (source or target):continue
        if str(c.responsible_department_id)!=v.get('source_department'):continue
        try:target_id,dept_id=UUID(v['target_category']),UUID(v['target_department'])
        except (KeyError,ValueError,TypeError,AttributeError):continue
        dest=await db.get(GrievanceCategory,target_id)
        dep=await db.get(Department,dept_id)
        if not dest or not dep or not dep.is_active or dest.responsible_department_id!=dep.id or not category_ordinary(dest):continue
        source_dep=await db.get(Department,UUID(v['source_department']))
        try: requester=await db.get(User,UUID(v['requested_by']))
        except (KeyError,ValueError,TypeError): requester=None
        result.append({'id':str(row.id),'source_category':c.name,'target_category':dest.name,'source_department':source_dep.name if source_dep else None,'target_department':dep.name,'requested_by':requester.display_name if requester else None,'requested_at':row.created_at,'reason':v['reason'],'reference':g.public_reference if source else None,'can_decide':target and v['requested_by']!=str(actor.user_id),'can_cancel':source and v['requested_by']==str(actor.user_id),'due_at':g.due_at})
    return result

async def decide_transfer(db,rid,actor,decision):
    if not actor.user_id or field_only(actor) or not any(code=='review:decide' for code,_ in actor.grants):fail(403)
    await take_quota(str(actor.user_id),'jurisdiction_decide',10)
    async with db.begin():
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==TRANSFER,IdempotencyRecord.id==rid))
        if not row or not row.resource_id:fail(404)
        g,c,d=await context(db,row.resource_id)
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.id==rid).with_for_update().execution_options(populate_existing=True))
        v=row.response_snapshot
        if not isinstance(v,dict) or row.status!='pending' or not row.expires_at or row.expires_at<=now():fail()
        if not ordinary(g,c) or str(c.id)!=v.get('source_category') or str(d)!=v.get('source_department') or g.version!=v.get('version'):fail()
        if decision=='cancel':
            if not scoped(actor,v.get('source_department')) or v.get('requested_by')!=str(actor.user_id):fail(403)
        elif not scoped(actor,v.get('target_department')) or v.get('requested_by')==str(actor.user_id):fail(403)
        if decision!='accept':
            row.status='cancelled' if decision=='cancel' else 'rejected';audit(db,actor,'jurisdiction.'+row.status,'grievance',g.id,after={'transfer_id':str(rid)});return {'status':row.status}
        route=await transferable(db,g,c,d)
        if g.version!=v['version'] or str(c.id)!=v['source_category'] or str(d)!=v['source_department']:fail()
        target=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==UUID(v['target_category'])).with_for_update(read=True).execution_options(populate_existing=True))
        if not target or not ordinary(g,target) or str(target.responsible_department_id)!=v['target_department']:fail()
        dep=await db.scalar(select(Department).where(Department.id==target.responsible_department_id).with_for_update(read=True))
        if not dep or not dep.is_active or target.sla_days is None:fail()
        policy=await active_policy(db,target.id)
        from backend.app.domain.policy import supported
        if not supported(policy.rules):fail(409,'Policy unavailable or ambiguous')
        sla=await db.scalar(select(SLARecord).where(SLARecord.grievance_id==g.id).with_for_update())
        if not sla or not g.due_at:fail()
        from backend.app.domain.grievance import sla_due
        from backend.app.agents.local_intelligence import master_priority
        from backend.app.agents.intake_hints import review_priority
        new_due=min(g.due_at,sla.target_at,sla_due(g.submitted_at,target.sla_days))
        old_category=str(c.id);g.category_id=target.id;route.department_id=dep.id;route.confirmation_status='suggested'
        g.due_at=new_due;sla.target_at=new_due;sla.policy_version_id=policy.id
        if sla.warning_at is not None:sla.warning_at=min(sla.warning_at,new_due)
        snap=dict(sla.calculation_snapshot) if isinstance(sla.calculation_snapshot,dict) else {};snap.pop('predictive_advisory',None);snap.pop('predictive_checked_at',None);snap.update({'jurisdiction_transfer':True,'target_sla_days':target.sla_days,'deadline_not_extended':True});sla.calculation_snapshot=snap
        priority=review_priority(master_priority(target,g.description),g.description,protected=False)
        levels={'low':0,'normal':1,'medium':2,'high':3,'critical':4}
        # Routing correction must not silently lower existing urgency.
        if levels.get(priority,0)>levels.get(g.priority,1):g.priority=priority
        sla.calculation_snapshot={**sla.calculation_snapshot,'base_priority':master_priority(target,g.description),'reported_impact_review_priority':g.priority}
        extra=g.extra_data if isinstance(g.extra_data,dict) else {}
        g.extra_data={**extra,'jurisdiction_transferred':True,'jurisdiction_transfer_at':now().isoformat()};g.status='submitted';g.version+=1
        # Old suggested grouping must not be interpreted under the new category.
        links=(await db.scalars(select(GrievanceRelation).where(or_(GrievanceRelation.source_grievance_id==g.id,GrievanceRelation.target_grievance_id==g.id),GrievanceRelation.confirmation_status=='suggested').with_for_update())).all()
        for link in links:link.confirmation_status='rejected'
        row.status='accepted'
        db.add(GrievanceStatusHistory(grievance_id=g.id,previous_status='triage',new_status='submitted',changed_by_user_id=actor.user_id,reason='Jurisdiction transfer accepted; fresh policy review required'))
        audit(db,actor,'jurisdiction.accepted','grievance',g.id,before={'category':old_category,'department':str(d)},after={'category':str(target.id),'department':str(dep.id),'transfer_id':str(rid),'deadline_not_extended':True,'version':g.version})
        db.add(OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='jurisdiction.transferred',payload={'grievance_id':str(g.id),'version':g.version}))
        return {'status':'accepted','version':g.version}

async def helpdesk_categories(db,actor,offset):
    helper(actor)
    rows=(await db.execute(select(GrievanceCategory,Department.name).join(Department,Department.id==GrievanceCategory.responsible_department_id).where(Department.is_active.is_(True),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False),GrievanceCategory.sla_days.is_not(None)).order_by(GrievanceCategory.code,GrievanceCategory.id).offset(offset).limit(100))).all()
    return [{'id':str(c.id),'name':c.name,'department':d} for c,d in rows if category_ordinary(c)]

async def notify_receiving_reviewers(db,department,requester):
    """Generic in-app notification; never disclose case data before acceptance."""
    from sqlalchemy.orm import aliased
    ur=aliased(UserRole);rp=aliased(RolePermission);permission=aliased(Permission)
    field_role=select(ur.id).join(rp,rp.role_id==ur.role_id).join(permission,permission.id==rp.permission_id).where(ur.user_id==User.id,permission.code=='field:assigned_only').correlate(User).exists()
    users=(await db.scalars(select(User.id).join(UserRole,UserRole.user_id==User.id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(
        User.id!=requester,User.is_active.is_(True),User.is_service_account.is_(False),staff_filter(User.id),Permission.code=='review:decide',
        or_(UserRole.scope_department_id.is_(None),UserRole.scope_department_id==department),~field_role).distinct().order_by(User.id).limit(200))).all()
    for uid in users:
        db.add(Notification(recipient_user_id=uid,channel='in_app',template_key='jurisdiction.review_requested',status='pending',payload={}))
