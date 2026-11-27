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
