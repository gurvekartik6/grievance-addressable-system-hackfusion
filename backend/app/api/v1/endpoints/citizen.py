from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from backend.app.core.auth import Principal, principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.citizen import Profile, DraftCreate, DraftUpdate, Confirm
from backend.app.services.citizen_service import CitizenService

router = APIRouter()

async def service(actor: Principal = Depends(principal), db=Depends(get_db_session)):
    if actor.user_id is None or not actor.allows('citizen:self'):
        raise HTTPException(403,'Citizen permission required')
    return CitizenService(db, actor.user_id)

@router.get('/me')
async def me(s=Depends(service)):
    p=await s.profile()
    return {'user_id':str(s.user_id),'profile':None if p is None else {'full_name':p.full_name,'preferred_language':p.preferred_language}}

@router.put('/citizen/profile')
async def save_profile(data: Profile, s=Depends(service)):
    p=await s.save_profile(data)
    return {'full_name':p.full_name,'preferred_language':p.preferred_language}

@router.get('/citizen/drafts')
async def list_drafts(response: Response,offset: int=Query(0,ge=0),limit: int=Query(30,ge=1,le=100),s=Depends(service)):
    response.headers['Cache-Control']='no-store'
    return await s.drafts(offset,limit)

@router.post('/citizen/drafts', status_code=201)
async def create(data: DraftCreate,key: str|None=Header(default=None,alias='Idempotency-Key',min_length=1,max_length=200),s=Depends(service)):
    if key is not None and not key.strip(): raise HTTPException(422,'Empty idempotency key')
    if key and key.startswith('offline:'):
        from backend.app.agents.tracing import trace_step
        with trace_step('offline_sync'):
            return await s.create_draft(data,key=key)
    return await s.create_draft(data,key=key) if key is not None else await s.create_draft(data)

@router.get('/citizen/drafts/{draft_id}')
async def get_draft(draft_id: UUID,response: Response,s=Depends(service)):
    response.headers['Cache-Control']='no-store'
    return await s.recover_draft(draft_id)

@router.patch('/citizen/drafts/{draft_id}')
async def edit(draft_id: UUID,data: DraftUpdate,s=Depends(service)):
    return await s.update_draft(draft_id,data)

@router.post('/citizen/drafts/{draft_id}/confirm')
async def confirm(draft_id: UUID,data: Confirm,key: str=Header(alias='Idempotency-Key',min_length=1,max_length=200),s=Depends(service)):
    if not key.strip(): raise HTTPException(422,'Empty idempotency key')
    return await s.confirm(draft_id,data,key)

@router.get('/citizen/grievances')
async def list_grievances(response: Response,offset: int=Query(0,ge=0),limit: int=Query(50,ge=1,le=100),prefix: str|None=Query(None,min_length=1,max_length=32,pattern="^[A-Za-z0-9-]+$"),s=Depends(service)):
    response.headers['Cache-Control']='no-store'
    return await s.grievances(offset=offset,limit=limit,prefix=prefix)

@router.get('/citizen/grievances/{tracking_reference}')
async def get_grievance(tracking_reference: str,s=Depends(service)):
    return await s.grievances(reference=tracking_reference)
