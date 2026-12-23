from uuid import UUID
from fastapi import APIRouter, Depends, Response, Header
from pydantic import BaseModel, ConfigDict, Field
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services.lifecycle import clarify
router=APIRouter()
class Clarification(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    text:str=Field(min_length=1,max_length=4000)
@router.post('/officer/grievances/{gid}/clarification')
async def request(gid:UUID,data:Clarification,actor=Depends(principal),db=Depends(get_db_session)):
    return await clarify(db,gid,data.version,data.text,actor)
@router.post('/citizen/grievances/{gid}/clarification')
async def answer(gid:UUID,data:Clarification,actor=Depends(principal),db=Depends(get_db_session)):
    return await clarify(db,gid,data.version,data.text,actor,respond=True)

from backend.app.services.resolution import operate
class ResolutionAction(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    text:str=Field(default='',max_length=4000)

class EvidenceObservation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    order_id:UUID
    observation:str=Field(min_length=1,max_length=1000)
    before_observation:str|None=Field(default=None,max_length=1000)
    after_observation:str|None=Field(default=None,max_length=1000)
    before_photo:str|None=Field(default=None,max_length=200000)
    after_photo:str|None=Field(default=None,max_length=200000)

class ResolutionProposal(ResolutionAction):
    evidence_items:list[EvidenceObservation]=Field(default_factory=list,max_length=20)

@router.post('/officer/grievances/{gid}/resolution/propose')
async def propose_resolution(gid:UUID,data:ResolutionProposal,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'propose')

@router.post('/officer/grievances/{gid}/resolution/approve')
async def approve_resolution(gid:UUID,data:ResolutionAction,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'approve')

@router.post('/citizen/grievances/{gid}/resolution/accept')
async def accept_resolution(gid:UUID,data:ResolutionAction,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    if not key: return await operate(db,gid,data,actor,'accept')
    from backend.app.services.idempotency import execute_idempotent
    return await execute_idempotent(db,actor_id=actor.user_id,scope='citizen.resolution.accept',key=key,
        request_value={'grievance_id':str(gid),'body':data.model_dump(mode='json')},
        operation=lambda:operate(db,gid,data,actor,'accept',transaction=False))

@router.post('/citizen/grievances/{gid}/resolution/dispute')
async def dispute_resolution(gid:UUID,data:ResolutionAction,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    if not key: return await operate(db,gid,data,actor,'dispute')
    from backend.app.services.idempotency import execute_idempotent
    return await execute_idempotent(db,actor_id=actor.user_id,scope='citizen.resolution.dispute',key=key,
        request_value={'grievance_id':str(gid),'body':data.model_dump(mode='json')},
        operation=lambda:operate(db,gid,data,actor,'dispute',transaction=False))

from typing import Literal
from backend.app.services.resolution import review_dispute
class DisputeReview(ResolutionAction):
    outcome:Literal['reopen','uphold']

@router.post('/officer/grievances/{gid}/resolution/dispute-review')
async def decide_dispute(gid:UUID,data:DisputeReview,actor=Depends(principal),db=Depends(get_db_session)):
    return await review_dispute(db,gid,data,actor)

from sqlalchemy import select
from fastapi import HTTPException
from backend.app.models.registry import Citizen, ResolutionRecord, HumanReview, CitizenDispute, EvidenceRecord
from backend.app.services.governance import context, authorize

@router.get('/citizen/grievances/{gid}/lifecycle')
async def citizen_lifecycle(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        g,c,d=await context(db,gid)
        owner=await db.get(Citizen,g.citizen_id) if g.citizen_id else None
        if not actor.user_id or not actor.allows('citizen:self') or not owner or owner.user_id!=actor.user_id:
            raise HTTPException(404,'Case unavailable')
        r=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
        question=None
        if g.status=='awaiting_clarification':
            review=await db.scalar(select(HumanReview).where(HumanReview.subject_id==gid,HumanReview.subject_type=='grievance',HumanReview.review_type=='clarification',HumanReview.status=='pending'))
            if review: question=(review.evidence_snapshot or {}).get('question')
        from backend.app.services.citizen_updates import public_updates
        updates = await public_updates(db, g, r)
        return {'status':g.status,'version':g.version,'resolution':r.resolution_summary if r and g.status in ('resolved','closed','disputed','reopened') else None,'question':question,'updates':updates}

@router.get('/officer/grievances/{gid}/lifecycle')
async def officer_lifecycle(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        g,c,d=await context(db,gid)
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        r=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
        dispute=await db.scalar(select(CitizenDispute).where(CitizenDispute.grievance_id==gid,CitizenDispute.status=='submitted').limit(1))
        clarifications=(await db.scalars(select(HumanReview).where(HumanReview.subject_id==gid,HumanReview.subject_type=='grievance',HumanReview.review_type=='clarification').order_by(HumanReview.created_at.desc()).limit(30))).all()
        return {'clarifications':[{'question':(x.evidence_snapshot or {}).get('question'),'response':(x.evidence_snapshot or {}).get('response'),'status':x.status} for x in clarifications],'status':g.status,'version':g.version,'resolution':r.resolution_summary if r else None,'dispute':dispute.dispute_reason if dispute else None,'observations':(r.evidence or {}).get('observations',[]) if r else []}


@router.get('/officer/grievances/{gid}/resolution/photo/{photo_id}')
async def resolution_photo(gid:UUID,photo_id:UUID,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        g,c,d=await context(db,gid)
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        from backend.app.agents.assistance import protected_description
        if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description):
            raise HTTPException(404,'Photo unavailable')
        r=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
        observations=(r.evidence or {}).get('observations',[]) if r else []
        ids=set()
        for item in observations if isinstance(observations,list) else []:
            pair=item.get('photo_pair') if isinstance(item,dict) else None
            if isinstance(pair,dict):ids.update(v for v in pair.values() if isinstance(v,str))
        if str(photo_id) not in ids:
            raise HTTPException(404,'Photo unavailable')
        photo=await db.scalar(select(EvidenceRecord).where(EvidenceRecord.id==photo_id,EvidenceRecord.subject_id==gid,
            EvidenceRecord.subject_type=='grievance',EvidenceRecord.evidence_type=='resolution_photo',EvidenceRecord.source_type=='OFFICER_UPLOAD'))
        if not photo:
            raise HTTPException(404,'Photo unavailable')
        from hashlib import sha256
        import base64
        encoded=(photo.provenance or {}).get('image_base64')
        try:
            valid=isinstance(encoded,str) and len(encoded)<=200000 and sha256(base64.b64decode(encoded,validate=True)).hexdigest()==photo.content_hash
        except (ValueError,TypeError):
            valid=False
        if not valid:
            raise HTTPException(404,'Photo unavailable')
        response.headers['Cache-Control']='no-store, private'
        return {'image_base64':encoded,'verification':'officer_reported_unverified','recorded_at':photo.created_at}


@router.post('/officer/grievances/{gid}/submit-resolution')
async def submit_resolution(gid:UUID,data:ResolutionProposal,actor=Depends(principal),db=Depends(get_db_session)):
    """Finish started primary work and submit evidence together, or do neither."""
    from backend.app.api.v1.endpoints.execution import Update
    from backend.app.models.registry import WorkOrder
    from backend.app.services import execution
    async with db.begin():
        g,c,d=await context(db,gid)
        if g.version!=data.version or g.status!='in_progress':
            execution.deny('Version conflict')
        a=await execution.acknowledged_assignment(db,gid,d)
        if a.assignee_user_id!=actor.user_id:
            raise HTTPException(403,'Assigned officer required')
        orders=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid,
            WorkOrder.department_id==d,execution.cycle_order_filter(a),WorkOrder.status=='in_progress'))).all()
        for order in orders:
            if not any(i.order_id==order.id for i in data.evidence_items):
                raise HTTPException(422,'Resolution evidence required')
            await execution.update_order(db,gid,order.id,Update(version=order.version,status='completed'),
                                         actor,transaction=False)
            await db.flush()
        return await operate(db,gid,data.model_copy(update={'version':g.version}),actor,'propose',transaction=False)
