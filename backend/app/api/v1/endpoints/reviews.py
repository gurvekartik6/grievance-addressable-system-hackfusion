from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services import governance
router=APIRouter()
class Version(BaseModel):
    expected_grievance_version:int=Field(ge=1)
class Decision(Version):
    decision:Literal['approve_for_assignment','reject']
    reason_code:Literal['EVIDENCE_SUFFICIENT','EVIDENCE_INSUFFICIENT','ROUTING_INCORRECT','OTHER']
    reason_summary:str=Field(min_length=1,max_length=1000)
@router.post('/officer/grievances/{grievance_id}/review')
async def open_task(grievance_id:UUID, data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    return await governance.open_review(db,grievance_id,data.expected_grievance_version,actor)
@router.get('/officer/review-tasks')
async def tasks(actor=Depends(principal),db=Depends(get_db_session),offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200)):
    return await governance.queue(db,actor,offset=offset,limit=limit)
@router.get('/review-tasks/{review_id}')
async def task(review_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    return await governance.queue(db,actor,review_id)
@router.post('/review-tasks/{review_id}/decisions')
async def decision(review_id:UUID,data:Decision,actor=Depends(principal),db=Depends(get_db_session)):
    return await governance.decide(db,review_id,data,actor)

@router.post('/review-tasks/{review_id}/workflow/checkpoint')
async def checkpoint(review_id:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    from backend.app.services.workflow_resume import operate
    return await operate(db,review_id,data.expected_grievance_version,actor,False)

@router.post('/review-tasks/{review_id}/workflow/resume')
async def resume(review_id:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    from backend.app.services.workflow_resume import operate
    return await operate(db,review_id,data.expected_grievance_version,actor,True)

@router.post('/officer/grievances/{grievance_id}/prepare-review')
async def prepare(grievance_id:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    return await governance.prepare_review(db,grievance_id,data.expected_grievance_version,actor)


@router.post('/officer/grievances/{grievance_id}/retry-enrichment')
async def retry_enrichment(grievance_id:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    from fastapi import HTTPException
    from backend.app.models.registry import OutboxEvent
    async with db.begin():
        g,c,d=await governance.context(db,grievance_id)
        governance.authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if g.status!='enrichment_delayed' or g.version!=data.expected_grievance_version:
            raise HTTPException(409,'Case state or version conflict')
        p=await governance.active_policy(db,c.id)
        governance.transition(db,g,'enrichment_pending',actor,p,'grievance.submitted')
        return {'status':g.status,'version':g.version}
