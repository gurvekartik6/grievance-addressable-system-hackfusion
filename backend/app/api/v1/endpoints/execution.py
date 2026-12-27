from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field, ConfigDict
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services import execution
router=APIRouter(prefix='/officer/grievances')
class Version(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
class Order(Version):
    department_id:UUID
    title:str=Field(min_length=1,max_length=240)
    instructions:str=Field(min_length=1,max_length=4000)
    dependencies:list[UUID]=Field(default_factory=list,max_length=100)
class Update(Version):
    status:Literal['in_progress','completed']
@router.get('/{gid}/assignment-recommendation')
async def recommend(gid:UUID, actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.recommendation(db,gid,actor)
@router.post('/{gid}/assignment')
async def assign(gid:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.assign(db,gid,data.version,actor)
@router.post('/{gid}/work-orders')
async def create(gid:UUID,data:Order,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    if not key:
        return await execution.create_order(db,gid,data,actor)
    from backend.app.services.idempotency import execute_idempotent
    return await execute_idempotent(db,actor_id=actor.user_id,scope='officer.work_order.create',
        key=key,request_value={'grievance_id':str(gid),'body':data.model_dump(mode='json')},
        operation=lambda: execution.create_order(db,gid,data,actor,transaction=False))
@router.patch('/{gid}/work-orders/{oid}')
async def update(gid:UUID,oid:UUID,data:Update,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    if not key:
        return await execution.update_order(db,gid,oid,data,actor)
    from backend.app.services.idempotency import execute_idempotent
    return await execute_idempotent(db,actor_id=actor.user_id,scope='officer.work_order.update',
        key=key,request_value={'grievance_id':str(gid),'work_order_id':str(oid),'body':data.model_dump(mode='json')},
        operation=lambda: execution.update_order(db,gid,oid,data,actor,transaction=False))


class SupportDepartment(Version):
    department_id:UUID

class SupportRequest(SupportDepartment):
    justification:str=Field(min_length=15,max_length=1200)
    required_action:str=Field(min_length=10,max_length=1200)

class OfficerDesignation(Version):
    assignee_user_id:UUID
    reason:str=Field(min_length=1,max_length=1000)

@router.post('/{gid}/support-departments')
async def support(gid:UUID,data:SupportRequest,actor=Depends(principal),db=Depends(get_db_session)):
    # Backward-compatible URL, but it must follow request -> receiving-department acceptance.
    return await execution.request_support(db,gid,data,actor)

@router.post('/{gid}/assignment/designate')
async def designate(gid:UUID,data:OfficerDesignation,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    if not key:
        return await execution.designate(db,gid,data,actor)
    from backend.app.services.idempotency import execute_idempotent
    return await execute_idempotent(db,actor_id=actor.user_id,scope='department.officer.designate',
        key=key,request_value={'grievance_id':str(gid),'body':data.model_dump(mode='json')},
        operation=lambda: execution.designate(db,gid,data,actor,transaction=False))

@router.post('/{gid}/assignment/acknowledge')
async def acknowledge(gid:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.acknowledge(db,gid,data.version,actor)


@router.post('/{gid}/work-orders/{oid}/escalate-dependency')
async def escalate_dependency(gid:UUID,oid:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.escalate_dependency(db,gid,oid,data,actor)

@router.post('/{gid}/assignment/reassign')
async def reassign(gid:UUID,data:OfficerDesignation,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.designate(db,gid,data,actor,reassign=True)

@router.post('/{gid}/support-requests')
async def request_support(gid:UUID,data:SupportRequest,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor)

@router.post('/{gid}/support-requests/accept')
async def accept_support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor,accept=True)

@router.post('/{gid}/support-requests/cancel')
async def cancel_support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor,cancel=True)


@router.post('/{gid}/assign-officer')
async def assign_officer(gid:UUID,data:OfficerDesignation,key:str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),actor=Depends(principal),db=Depends(get_db_session)):
    """One explicit human approval; replay returns the original committed result."""
    from fastapi import HTTPException
    from sqlalchemy import select
    from backend.app.api.v1.endpoints.reviews import Decision
    from backend.app.models.registry import Assignment, HumanReview
    from backend.app.services import governance
    from backend.app.services.idempotency import execute_idempotent
    from backend.app.services.staff_roles import department_scope

    async def apply():
        scope=department_scope(actor)
        g,c,d=await governance.context(db,gid)
        if d!=scope:
            raise HTTPException(403,'Department administrator required')
        if g.version!=data.version:
            execution.deny('Version conflict')
        if g.status in ('triage','reopened'):
            await governance.open_review(db,gid,g.version,actor,transaction=False)
            await db.flush()
        if g.status=='human_review':
            review=await db.scalar(select(HumanReview.id).where(HumanReview.subject_id==gid,
                HumanReview.subject_type=='grievance',HumanReview.status=='pending',
                HumanReview.review_type=='assignment').order_by(HumanReview.created_at.desc()).limit(1))
            if not review:
                execution.deny('Review unavailable')
            decision=Decision(expected_grievance_version=g.version,decision='approve_for_assignment',
                reason_code='EVIDENCE_SUFFICIENT',reason_summary=data.reason)
            await governance.decide(db,review,decision,actor,transaction=False)
            await db.flush()
        if g.status=='assignment_pending':
            await execution.assign(db,gid,g.version,actor,transaction=False)
            await db.flush()
        previous=await db.scalar(select(Assignment.assignee_user_id).where(
            Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned'))
        return await execution.designate(db,gid,data.model_copy(update={'version':g.version}),
            actor,reassign=previous is not None,transaction=False)

    if key:
        return await execute_idempotent(db,actor_id=actor.user_id,scope='department.assign_officer',
            key=key,request_value={'grievance_id':str(gid),'body':data.model_dump(mode='json')},operation=apply)
    async with db.begin():
        return await apply()


async def ensure_primary_order(db,gid,actor,version):
    from fastapi import HTTPException
    from sqlalchemy import select
    from backend.app.models.registry import WorkOrder
    from backend.app.services.governance import context
    g,c,d=await context(db,gid)
    execution.authorize(actor,d,g,c)
    if g.version!=version or g.status not in ('assigned','in_progress'):
        execution.deny('Version conflict')
    a=await execution.acknowledged_assignment(db,gid,d)
    if a.assignee_user_id!=actor.user_id:
        raise HTTPException(403,'Assigned officer required')
    existing=await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id==gid,
        WorkOrder.department_id==d,execution.cycle_order_filter(a)).limit(1))
    if existing:
        return {'order_id':str(existing),'version':g.version}
    return await execution.create_order(db,gid,Order(version=g.version,department_id=d,
        title='Inspect and resolve complaint',
        instructions='Verify the reported issue and document the work completed.'),
        actor,transaction=False)


@router.post('/{gid}/accept')
async def accept(gid:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        ack=await execution.acknowledge(db,gid,data.version,actor,transaction=False)
        await db.flush()
        return await ensure_primary_order(db,gid,actor,ack['version'])


@router.post('/{gid}/prepare-work')
async def prepare_work(gid:UUID,data:Version,actor=Depends(principal),db=Depends(get_db_session)):
    """Resume accepted assignments created before automatic order creation."""
    async with db.begin():
        return await ensure_primary_order(db,gid,actor,data.version)
