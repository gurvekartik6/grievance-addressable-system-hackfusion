"""Versioned clarification workflow; text remains in restricted review records."""
from contextlib import nullcontext
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select
from backend.app.models.registry import Citizen, HumanReview, GrievanceCategory
from backend.app.services.governance import context, authorize, active_policy, transition
from backend.app.domain.policy import evaluate

async def clarify(db, gid, version, text, actor, respond=False, *, transaction=True, external=False):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d=await context(db,gid)
        if external:
            from backend.app.services.live_communication import eligible
            c=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==g.category_id).with_for_update(read=True).execution_options(populate_existing=True))
            if not respond or not eligible(g,c) or c.responsible_department_id!=d:
                raise HTTPException(409,'Continue securely in the portal')
        if respond:
            owner=await db.get(Citizen,g.citizen_id) if g.citizen_id else None
            if not actor.user_id or not owner or owner.user_id!=actor.user_id or not actor.allows('citizen:self'):
                raise HTTPException(403,'Citizen permission required')
        else:
            authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        expected='awaiting_clarification' if respond else 'triage'
        if g.version!=version or g.status!=expected:
            raise HTTPException(409,'Case state or version conflict')
        p=await active_policy(db,c.id)
        try: evaluate(p.rules,g,c)
        except ValueError: raise HTTPException(409,'Unsupported policy')
        if not text.strip(): raise HTTPException(422,'Text required')
        if respond:
            r=await db.scalar(select(HumanReview).where(HumanReview.subject_type=='grievance',HumanReview.subject_id==gid,HumanReview.review_type=='clarification',HumanReview.status=='pending').with_for_update())
            if not r or r.evidence_snapshot.get('grievance_version')!=version: raise HTTPException(409,'Clarification unavailable')
            r.evidence_snapshot={**r.evidence_snapshot,'response':text}
            r.status='completed'; r.reviewed_at=datetime.now(timezone.utc)
            target='triage'; event='lifecycle.clarification_answered'
        else:
            r=HumanReview(id=uuid4(),subject_type='grievance',subject_id=gid,review_type='clarification',evidence_snapshot={'question':text,'grievance_version':version+1,'policy_id':str(p.id)})
            db.add(r); target='awaiting_clarification'; event='lifecycle.clarification_requested'
        transition(db,g,target,actor,p,event)
        return {'clarification_id':str(r.id),'status':target,'version':g.version}
