from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime
from backend.app.core.auth import principal
from backend.app.agents.civic import report, simulate
from scripts.data_validation.loader import load_all_datasets
router=APIRouter()

def authorize(actor):
    if actor.user_id is None or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Forbidden')

@router.get('/admin/civic-intelligence')
async def analytics(actor=Depends(principal)):
    authorize(actor)
    return report(load_all_datasets()['mock_grievance_history.csv'])

class Scenario(BaseModel):
    queue:int=Field(ge=0,le=100000)
    staff:int=Field(ge=1,le=100000)
    jobs_per_staff_day:int=Field(ge=1,le=100000)
    arrivals_per_day:int=Field(ge=0,le=100000)
    sla_days:int=Field(ge=1,le=100000)
    snapshot:datetime

@router.post('/admin/civic-intelligence/simulate')
async def simulation(body:Scenario, actor=Depends(principal)):
    authorize(actor)
    if body.snapshot.utcoffset() is None:
        raise HTTPException(422,'Snapshot must include timezone')
    return simulate(**body.model_dump())


from uuid import UUID
from fastapi import Query
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services.outbox import dead_letters, retry_dead_letter

class RetryEvent(BaseModel):
    expected_attempts:int=Field(ge=1)

@router.get('/admin/outbox/dead-letters')
async def recovery_queue(offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),actor=Depends(principal),db=Depends(get_db_session)):
    return await dead_letters(db,actor,offset,limit)

@router.post('/admin/outbox/{event_id}/retry')
async def recover_event(event_id:UUID,body:RetryEvent,actor=Depends(principal),db=Depends(get_db_session)):
    return await retry_dead_letter(db,event_id,body.expected_attempts,actor)
