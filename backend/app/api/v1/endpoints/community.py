from uuid import UUID
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,ConfigDict,StrictBool
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services import community_incidents as svc
router=APIRouter()
class Publish(BaseModel):
    model_config=ConfigDict(extra='forbid')
    enabled:StrictBool
class Subscribe(Publish):
    affected:StrictBool=False
@router.post('/officer/grievances/{gid}/community-publication')
async def publish(gid:UUID,data:Publish,actor=Depends(principal),db=Depends(get_db_session)):return await svc.publish(db,gid,actor,data.enabled)
@router.get('/citizen/community-incidents')
async def listing(offset:int=Query(0,ge=0,le=10000),actor=Depends(principal),db=Depends(get_db_session)):return await svc.listing(db,actor,offset)
@router.put('/citizen/community-incidents/{pid}/subscription')
async def subscribe(pid:UUID,data:Subscribe,actor=Depends(principal),db=Depends(get_db_session)):return await svc.subscribe(db,pid,actor,data.enabled,data.affected)

@router.get('/officer/grievances/{gid}/community-publication')
async def status(gid:UUID,actor=Depends(principal),db=Depends(get_db_session)):return await svc.publication_status(db,gid,actor)
