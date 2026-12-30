from contextlib import nullcontext
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, or_, and_, cast, String
from backend.app.models.registry import (Grievance, GrievanceCategory, GrievanceDepartment, PolicyVersion, HumanReview, AuditLog, OutboxEvent, GrievanceStatusHistory, CitizenDispute, EvidenceRecord)
from backend.app.domain.policy import evaluate, category_policy
from backend.app.services.worker_isolation import case_filter

async def active_policy(db, category_id):
    """Prefer the department policy; retain category-level release compatibility."""
    now = datetime.now(timezone.utc)
    category = await db.get(GrievanceCategory, category_id)
    if category is None or category.responsible_department_id is None:
        raise HTTPException(409, "Category routing unavailable")
    department_key = f"department:{category.responsible_department_id}"
    department_rows = (await db.scalars(select(PolicyVersion).where(
        PolicyVersion.policy_key == department_key,
        PolicyVersion.status == "active",
        PolicyVersion.effective_from <= now,
        or_(PolicyVersion.effective_until.is_(None), PolicyVersion.effective_until > now),
    ).order_by(PolicyVersion.version.desc()).limit(2))).all()
    if len(department_rows) > 1:
        raise HTTPException(409, "Department policy unavailable or ambiguous")
    if department_rows:
        try:
            category_policy(department_rows[0].rules, category)
        except ValueError as exc:
            raise HTTPException(409, "Department policy does not cover this category") from exc
        return department_rows[0]
    rows = (await db.scalars(select(PolicyVersion).where(
        PolicyVersion.policy_key == f"category:{category_id}",
        PolicyVersion.status == "active",
        PolicyVersion.effective_from <= now,
        or_(PolicyVersion.effective_until.is_(None), PolicyVersion.effective_until > now),
    ).limit(2))).all()
    if len(rows) != 1:
        raise HTTPException(409, "Policy unavailable or ambiguous")
    return rows[0]


async def require_policy_evidence(db, grievance, category, policy):
    """Fail closed until every policy-required evidence type is uploaded."""
    try:
        config = category_policy(policy.rules, category)
    except ValueError as exc:
        raise HTTPException(409, "Department policy is unavailable") from exc
    required = {str(value).strip().casefold() for value in config.get("required_documents", [])}
    if not required:
        return
    rows = (await db.scalars(select(EvidenceRecord.provenance["document_type"].astext).where(
        EvidenceRecord.subject_type == "grievance",
        EvidenceRecord.subject_id == grievance.id,
        EvidenceRecord.source_type == "CITIZEN_UPLOAD",
        EvidenceRecord.provenance["document_type"].astext.is_not(None),
        EvidenceRecord.verification_status != "rejected",
    ))).all()
    present = {str(value).strip().casefold() for value in rows if value}
    missing = sorted(required - present)
    if missing:
        raise HTTPException(409, "Required evidence is missing: " + ", ".join(missing))

async def context(db, grievance_id):
    g=await db.scalar(select(Grievance).where(Grievance.id==grievance_id,case_filter()).with_for_update())
    if g is None: raise HTTPException(404,'Case unavailable')
    c=await db.get(GrievanceCategory,g.category_id)
    if c is None: raise HTTPException(409,'Category unavailable')
    d=c.responsible_department_id
    if d is None or not await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,GrievanceDepartment.department_id==d,GrievanceDepartment.involvement_type=='primary')): raise HTTPException(409,'Routing unavailable')
    return g,c,d

def authorize(actor, department, sensitive):
    if actor.user_id is None or not actor.allows('review:decide',department) or (sensitive and not actor.allows('review:sensitive',department)):
        raise HTTPException(403,'Review permission required')

def transition(db,g,target,actor,policy,event):
    previous=g.status; g.status=target; g.version+=1
    correlation=str(uuid4())
    db.add_all([GrievanceStatusHistory(grievance_id=g.id,previous_status=previous,new_status=target,changed_by_user_id=actor.user_id),AuditLog(actor_user_id=actor.user_id,actor_type='user',action=event,subject_type='grievance',subject_id=g.id,policy_reference=str(policy.id),correlation_id=correlation,before_snapshot={'status':previous},after_snapshot={'status':target,'version':g.version}),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type=event,payload={'grievance_id':str(g.id),'version':g.version,'status':target})])
    return correlation

async def open_review(db, grievance_id, version, actor, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,grievance_id)
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if g.status not in ('triage','reopened') or g.version!=version: raise HTTPException(409,'Case state or version conflict')
        if g.status=='reopened' and await db.scalar(select(CitizenDispute.id).where(CitizenDispute.grievance_id==g.id,CitizenDispute.status=='submitted').limit(1)):
            raise HTTPException(409,'Independent dispute review required before new assignment')
        p=await active_policy(db,c.id)
        try: result=evaluate(p.rules,g,c)
        except ValueError as e: raise HTTPException(409,str(e)) from e
        await require_policy_evidence(db, g, c, p)
        transition(db,g,'human_review',actor,p,'review.requested')
        r=HumanReview(id=uuid4(),subject_type='grievance',subject_id=g.id,review_type='assignment',evidence_snapshot={**result,'policy_id':str(p.id),'policy_version':p.version,'department_id':str(d),'grievance_version':g.version})
        db.add(r)
        return {'review_id':str(r.id),'version':g.version}

def snapshot_matches(snapshot, policy, department, evaluation):
    return (snapshot.get('policy_id') == str(policy.id)
            and snapshot.get('policy_version') == policy.version
            and snapshot.get('department_id') == str(department)
            and all(snapshot.get(key) == value for key, value in evaluation.items()))

async def decide(db, review_id, data, actor, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        # Consistent lock order for both individual and combined review actions.
        subject=await db.scalar(select(HumanReview.subject_id).where(HumanReview.id==review_id,
            HumanReview.subject_type=='grievance',HumanReview.review_type=='assignment'))
        if subject is None: raise HTTPException(404,'Review unavailable')
        g,c,d=await context(db,subject)
        r=await db.scalar(select(HumanReview).where(HumanReview.id==review_id,
            HumanReview.subject_id==subject).with_for_update())
        if r is None: raise HTTPException(404,'Review unavailable')
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if r.assigned_reviewer_id not in (None,actor.user_id): raise HTTPException(403,'Review assigned to another reviewer')
        if r.status!='pending' or g.status!='human_review' or g.version!=data.expected_grievance_version or r.evidence_snapshot.get('grievance_version')!=g.version: raise HTTPException(409,'Review state or version conflict')
        p=await active_policy(db,c.id)
        try: result=evaluate(p.rules,g,c)
        except ValueError as e: raise HTTPException(409,str(e)) from e
        if not snapshot_matches(r.evidence_snapshot,p,d,result): raise HTTPException(409,'Policy or routing changed; review blocked')
        await require_policy_evidence(db, g, c, p)
        r.status='completed'; r.decision=data.decision; r.decision_reason=data.reason_code; r.assigned_reviewer_id=actor.user_id; r.reviewed_at=datetime.now(timezone.utc)
        r.evidence_snapshot={**r.evidence_snapshot,'decision_reason_summary':getattr(data,'reason_summary',data.reason_code)}
        target='assignment_pending' if data.decision=='approve_for_assignment' else 'triage'
        correlation=transition(db,g,target,actor,p,'review.decision_recorded')
        return {'decision_id':str(r.id),'status':target,'version':g.version,'audit_correlation_id':correlation}

async def queue(db,actor,review_id=None,offset=0,limit=200):
    q=select(HumanReview,Grievance,GrievanceCategory).join(Grievance,HumanReview.subject_id==Grievance.id).join(GrievanceCategory,Grievance.category_id==GrievanceCategory.id).where(case_filter(),HumanReview.subject_type=='grievance',HumanReview.review_type=='assignment',HumanReview.status=='pending',Grievance.status=='human_review')
    dcol=GrievanceCategory.responsible_department_id
    def scope(cap):
        return True if actor.allows(cap) else dcol.in_([d for code,d in actor.grants if code==cap and d is not None])
    q=q.where(dcol.is_not(None),scope('review:decide'),HumanReview.evidence_snapshot['department_id'].astext==cast(dcol,String),or_(HumanReview.assigned_reviewer_id.is_(None),HumanReview.assigned_reviewer_id==actor.user_id),or_(and_(Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)),scope('review:sensitive')))
    if review_id: q=q.where(HumanReview.id==review_id)
    result=[]
    for r,g,c in (await db.execute(q.order_by(HumanReview.created_at,HumanReview.id).offset(offset).limit(limit))).all():
        d=c.responsible_department_id
        if d is None or r.evidence_snapshot.get('department_id')!=str(d): continue
        if r.assigned_reviewer_id not in (None,actor.user_id): continue
        try: authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        except HTTPException: continue
        result.append({'review_id':str(r.id),'grievance_id':str(g.id),'reference':g.public_reference,'version':g.version,'evidence':r.evidence_snapshot})
    if review_id:
        if not result: raise HTTPException(404,'Review unavailable')
        return result[0]
    return result


async def prepare_review(db, grievance_id, version, actor):
    """Explicit officer fallback for cases waiting for unavailable enrichment."""
    async with db.begin():
        g,c,d=await context(db,grievance_id)
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if g.status not in ('submitted','enrichment_pending','enrichment_delayed') or g.version!=version:
            raise HTTPException(409,'Case state or version conflict')
        p=await active_policy(db,c.id)
        try: evaluate(p.rules,g,c)
        except ValueError: raise HTTPException(409,'Unsupported policy')
        await require_policy_evidence(db, g, c, p)
        if g.status=='submitted':
            transition(db,g,'enrichment_pending',actor,p,'enrichment.started')
        if g.status=='enrichment_pending':
            transition(db,g,'enrichment_delayed',actor,p,'enrichment.manual_fallback')
        transition(db,g,'triage',actor,p,'enrichment.manual_triage')
        return {'status':g.status,'version':g.version,'analysis':'manual_fallback','execution_authorized':False}
