from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from datetime import UTC, date, datetime
from backend.app.agents.district_insights import historical_view, operations_view
from backend.app.core.auth import principal
from backend.app.agents.civic import report, simulate
from backend.app.agents.active_history import history_rows
from backend.app.infrastructure.database.session import get_db_session
router=APIRouter()

def authorize(actor):
    if actor.user_id is None or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Forbidden')

@router.get('/admin/civic-intelligence')
async def analytics(actor=Depends(principal),db=Depends(get_db_session)):
    authorize(actor)
    async with db.begin():
        result=report(await history_rows(db))
        candidates={uuid5(NAMESPACE_URL,kind+':'+f['evidence_hash']):f for kind in ('root_cause_candidates','anomaly_candidates','recommendations') for f in result[kind]}
        if candidates:
            logs=(await db.scalars(select(AuditLog).where(AuditLog.subject_id.in_(list(candidates)),AuditLog.action=='intelligence.finding_reviewed'))).all()
            for log in logs:
                candidates[log.subject_id]['human_status']=log.after_snapshot['decision']
    return result

class Scenario(BaseModel):
    queue:int=Field(ge=0,le=100000)
    staff:int=Field(ge=1,le=100000)
    jobs_per_staff_day:int=Field(ge=1,le=100000)
    arrivals_per_day:int=Field(ge=0,le=100000)
    sla_days:int=Field(ge=1,le=100000)
    snapshot:datetime
    staff_change:int=Field(default=0,ge=-100000,le=100000)
    extra_arrivals:int=Field(default=0,ge=0,le=100000)
    department_unavailable:bool=False
    revised_sla_days:int|None=Field(default=None,ge=1,le=100000)

@router.post('/admin/civic-intelligence/simulate')
async def simulation(body:Scenario, actor=Depends(principal)):
    authorize(actor)
    if body.snapshot.utcoffset() is None:
        raise HTTPException(422,'Snapshot must include timezone')
    if body.staff + body.staff_change < 0:
        raise HTTPException(422, 'Cannot remove more staff than available')
    return simulate(**body.model_dump())


from uuid import UUID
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


from typing import Literal
from uuid import uuid4, uuid5, NAMESPACE_URL
from sqlalchemy import select, text
from backend.app.models.registry import AuditLog

class FindingDecision(BaseModel):
    evidence_hash:str=Field(pattern=r'^[a-f0-9]{64}$')
    kind:Literal['root_cause_candidates','anomaly_candidates','recommendations']
    decision:Literal['investigate','dismiss']
    reason:str=Field(min_length=1,max_length=1000)

@router.post('/admin/civic-intelligence/review')
async def review_finding(body:FindingDecision,actor=Depends(principal),db=Depends(get_db_session)):
    authorize(actor)
    subject=uuid5(NAMESPACE_URL,body.kind+':'+body.evidence_hash)
    async with db.begin():
        findings=report(await history_rows(db))[body.kind]
        if not any(f['evidence_hash']==body.evidence_hash for f in findings) or not body.reason.strip():
            raise HTTPException(422,'Current evidence and reason required')
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':int.from_bytes(subject.bytes[:8],'big',signed=True)})
        prior=await db.scalar(select(AuditLog.id).where(AuditLog.subject_id==subject,AuditLog.action=='intelligence.finding_reviewed').limit(1))
        if prior:
            raise HTTPException(409,'Finding already reviewed')
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='intelligence.finding_reviewed',subject_type='intelligence_finding',subject_id=subject,correlation_id=str(uuid4()),after_snapshot=body.model_dump()))
    return {'decision':body.decision,'evidence_hash':body.evidence_hash,'execution_authorized':False}





@router.get('/admin/civic-intelligence/explore')
async def explore(
    start: date | None = None, end: date | None = None,
    department: str | None = Query(None, max_length=100),
    category: str | None = Query(None, max_length=100),
    status: str | None = Query(None, max_length=60),
    actor=Depends(principal), db=Depends(get_db_session),
):
    authorize(actor)
    if start and end and start > end:
        raise HTTPException(422, "Start date must precede or equal end date")
    async with db.begin():
        rows = await history_rows(db)
    return historical_view(rows, start=start, end=end, department=department, category=category, status=status)


@router.get('/admin/civic-intelligence/early-warning')
async def early_warning(actor=Depends(principal), db=Depends(get_db_session)):
    authorize(actor)
    async with db.begin():
        return await operations_view(db, await history_rows(db), datetime.now(UTC))
