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

from backend.app.services.resolution import operate
class ResolutionAction(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    text:str=Field(default='',max_length=4000)

@router.post('/officer/grievances/{gid}/resolution/propose')
async def propose_resolution(gid:UUID,data:ResolutionAction,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'propose')

@router.post('/officer/grievances/{gid}/resolution/approve')
async def approve_resolution(gid:UUID,data:ResolutionAction,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'approve')

@router.post('/citizen/grievances/{gid}/resolution/accept')
async def accept_resolution(gid:UUID,data:ResolutionAction,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'accept')

@router.post('/citizen/grievances/{gid}/resolution/dispute')
async def dispute_resolution(gid:UUID,data:ResolutionAction,actor=Depends(principal),db=Depends(get_db_session)):
    return await operate(db,gid,data,actor,'dispute')

from typing import Literal
from backend.app.services.resolution import review_dispute
class DisputeReview(ResolutionAction):
    outcome:Literal['reopen','uphold']

@router.post('/officer/grievances/{gid}/resolution/dispute-review')
async def decide_dispute(gid:UUID,data:DisputeReview,actor=Depends(principal),db=Depends(get_db_session)):
    return await review_dispute(db,gid,data,actor)
