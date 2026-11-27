from uuid import UUID
from fastapi import APIRouter, Depends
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
