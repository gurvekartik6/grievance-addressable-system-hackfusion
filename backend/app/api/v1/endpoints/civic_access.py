from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,ConfigDict,Field,model_validator,field_validator
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.citizen import DraftCreate
from backend.app.services import civic_access as svc
router=APIRouter()
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True,allow_inf_nan=False)
class Assisted(Strict):
    code:str=Field(min_length=32,max_length=32,pattern=r'^[A-Za-z0-9_-]+$')
    draft:DraftCreate
class Evidence(Strict):
    latitude:float|None=Field(None,ge=-90,le=90)
    longitude:float|None=Field(None,ge=-180,le=180)
    landmark:str=Field('',max_length=180)
    photo:str|None=Field(None,min_length=1,max_length=200000)
    consent:Literal[True]
    @field_validator('consent',mode='before')
    @classmethod
    def explicit_consent(cls,value):
        if value is not True:raise ValueError('Explicit consent required')
        return value
    @model_validator(mode='after')
    def validate_pair(self):
        if (self.latitude is None)!=(self.longitude is None) or (self.latitude is None and not self.landmark and not self.photo):
            raise ValueError('Provide paired coordinates, landmark or photo')
        return self
class Transfer(Strict):
    version:int=Field(ge=1)
    category_id:UUID
    reason:Literal['incorrect_department','incorrect_category','jurisdiction_mismatch']
class Decision(Strict):
    decision:Literal['accept','reject','cancel']
@router.post('/citizen/assisted-consent')
async def consent(actor=Depends(principal),db=Depends(get_db_session)):return await svc.issue_consent(db,actor)
@router.delete('/citizen/assisted-consent')
async def revoke(actor=Depends(principal),db=Depends(get_db_session)):return await svc.revoke_consent(db,actor)
@router.post('/admin/assisted-drafts')
async def assisted(data:Assisted,actor=Depends(principal),db=Depends(get_db_session)):return await svc.assisted_create(db,actor,data.code,data.draft)
@router.post('/citizen/grievances/{gid}/site-evidence')
async def evidence(gid:UUID,data:Evidence,actor=Depends(principal),db=Depends(get_db_session)):return await svc.add_evidence(db,gid,actor,data)
@router.get('/workspace/grievances/{gid}/site-evidence')
async def view(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):return await svc.evidence_view(db,gid,actor)
@router.get('/workspace/grievances/{gid}/site-evidence/{pid}')
async def photo(gid:UUID,pid:UUID,actor=Depends(principal),db=Depends(get_db_session)):return await svc.evidence_view(db,gid,actor,pid)
@router.get('/officer/grievances/{gid}/transfer-options')
async def options(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):return await svc.transfer_options(db,gid,actor)
@router.post('/officer/grievances/{gid}/transfer')
async def transfer(gid:UUID,data:Transfer,actor=Depends(principal),db=Depends(get_db_session)):return await svc.request_transfer(db,gid,actor,data)
@router.get('/officer/transfers')
async def transfers(offset:int=Query(0,ge=0,le=10000),actor=Depends(principal),db=Depends(get_db_session)):return await svc.transfer_list(db,actor,offset)
@router.post('/officer/transfers/{rid}/decision')
async def decision(rid:UUID,data:Decision,actor=Depends(principal),db=Depends(get_db_session)):return await svc.decide_transfer(db,rid,actor,data.decision)

@router.get('/admin/assisted-categories')
async def categories(offset:int=Query(0,ge=0,le=10000),actor=Depends(principal),db=Depends(get_db_session)):return await svc.helpdesk_categories(db,actor,offset)
