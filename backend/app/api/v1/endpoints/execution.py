from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends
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
async def create(gid:UUID,data:Order,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.create_order(db,gid,data,actor)
@router.patch('/{gid}/work-orders/{oid}')
async def update(gid:UUID,oid:UUID,data:Update,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.update_order(db,gid,oid,data,actor)


class SupportDepartment(Version):
    department_id:UUID

class OfficerDesignation(Version):
    assignee_user_id:UUID
    reason:str=Field(min_length=1,max_length=1000)

@router.post('/{gid}/support-departments')
async def support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.coordinate(db,gid,data,actor)

@router.post('/{gid}/assignment/designate')
async def designate(gid:UUID,data:OfficerDesignation,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.designate(db,gid,data,actor)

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
async def request_support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor)

@router.post('/{gid}/support-requests/accept')
async def accept_support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor,accept=True)

@router.post('/{gid}/support-requests/cancel')
async def cancel_support(gid:UUID,data:SupportDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    return await execution.request_support(db,gid,data,actor,cancel=True)
