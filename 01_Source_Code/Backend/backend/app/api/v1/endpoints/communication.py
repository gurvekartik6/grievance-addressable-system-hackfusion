from fastapi import APIRouter,Depends,HTTPException,Query,Request,Response
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.simulation import SimulatedMessage
from backend.app.services.communication_inbox import receive,history
from backend.app.services.demo_identity import enabled

router=APIRouter()
def local_only(request):
    if not enabled() or not request.client or request.client.host not in ('127.0.0.1','::1','localhost','testclient'):
        raise HTTPException(404,'Unavailable')

@router.post('/demo/communication/inbox')
async def inbox(data:SimulatedMessage,request:Request,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    local_only(request)
    response.headers['Cache-Control']='no-store'
    return await receive(db,actor,data)

@router.get('/demo/communication/inbox')
async def list_inbox(request:Request,response:Response,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=50),actor=Depends(principal),db=Depends(get_db_session)):
    local_only(request)
    response.headers['Cache-Control']='no-store'
    return await history(db,actor,offset,limit)


from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from fastapi.responses import PlainTextResponse
from backend.app.services import channel_consent,provider_callbacks
from backend.app.core.config import settings

class ConsentChange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    channel:Literal['email','sms','whatsapp']
    enabled:bool

@router.get('/workspace/channel-consent')
async def consent_status(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id:raise HTTPException(403,'Permission denied')
    response.headers['Cache-Control']='no-store'
    return await channel_consent.overview(db,actor.user_id)

@router.post('/workspace/channel-consent')
async def consent_change(data:ConsentChange,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    response.headers['Cache-Control']='no-store'
    from backend.app.core.rate_limits import take_quota
    await take_quota(str(actor.user_id),'channel_consent',10)
    return await channel_consent.change(db,actor,data.channel,data.enabled)

@router.post('/webhooks/resend')
async def resend_webhook(request:Request,db=Depends(get_db_session)):
    event=provider_callbacks.verify_resend(await provider_callbacks.bounded_body(request),request.headers)
    from backend.app.services.resend_inbound import prepare
    # Strip any provider payload field reserved for internal enrichment.
    if isinstance(event,dict):event.pop('_verified_intake',None)
    await prepare(event)
    async with db.begin():
        await provider_callbacks.resend_event(db,event)
    return {'received':True}

@router.get('/webhooks/whatsapp')
async def whatsapp_challenge(request:Request):
    import hmac
    provider_callbacks.enabled(settings.whatsapp_verify_token)
    q=request.query_params
    challenge=q.get('hub.challenge','')
    if q.get('hub.mode')!='subscribe' or not challenge.isascii() or not challenge.isdigit() or len(challenge)>100 or not hmac.compare_digest(q.get('hub.verify_token',''),settings.whatsapp_verify_token):
        raise HTTPException(403,'Invalid webhook challenge')
    return PlainTextResponse(challenge)

@router.post('/webhooks/whatsapp')
async def whatsapp_webhook(request:Request,db=Depends(get_db_session)):
    event=provider_callbacks.verify_meta(await provider_callbacks.bounded_body(request),request.headers)
    async with db.begin():
        await provider_callbacks.meta_event(db,event)
    return {'received':True}

@router.post('/webhooks/twilio')
async def twilio_webhook(request:Request,db=Depends(get_db_session)):
    if request.headers.get('content-type','').split(';')[0].lower()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Unsupported webhook content type')
    event=provider_callbacks.verify_twilio(await provider_callbacks.bounded_body(request),request.headers)
    async with db.begin():
        inbound=await provider_callbacks.twilio_event(db,event)
    return Response('<Response/>',media_type='application/xml') if inbound else Response(status_code=204)


@router.get('/citizen/external-intake')
async def external_status(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    from backend.app.services.external_intake import status
    response.headers['Cache-Control']='no-store'
    return await status(db,actor)

class ExternalSession(BaseModel):
    model_config=ConfigDict(extra='forbid')
    channel:Literal['email','sms','whatsapp']

@router.post('/citizen/external-intake/session')
async def external_session(data:ExternalSession,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    from backend.app.services.external_intake import issue
    from backend.app.core.rate_limits import take_quota
    response.headers['Cache-Control']='no-store'
    await take_quota(str(actor.user_id),'external_session',5)
    return await issue(db,actor,data.channel)


@router.post('/webhooks/n8n')
async def n8n_webhook(request:Request,db=Depends(get_db_session)):
    from backend.app.services.n8n_completion import verify,observe
    dispatch_id,event_id,status=verify(await provider_callbacks.bounded_body(request),request.headers)
    from backend.app.agents.tracing import trace_step
    with trace_step('n8n_completion',dispatch_id.hex):
        async with db.begin():
            await observe(db,dispatch_id,event_id,status)
    return {'received':True}


class PhoneProof(BaseModel):
    model_config = ConfigDict(extra='forbid')
    phone: str = Field(pattern=r'^\+[1-9][0-9]{7,14}$')
    code: str | None = Field(default=None, pattern=r'^[0-9]{4,10}$')


@router.get('/citizen/contact')
async def contact(response: Response, actor=Depends(principal), db=Depends(get_db_session)):
    from backend.app.services.contact_identity import identity, bound, User
    response.headers['Cache-Control'] = 'no-store'
    await identity(db, actor)
    phone = (await db.get(User, actor.user_id)).phone_number
    return {'email': actor.verified_email, 'phone': phone[-4:] if await bound(db, actor.user_id, phone) else None}


@router.post('/citizen/contact/phone')
async def phone_verify(data: PhoneProof, actor=Depends(principal), db=Depends(get_db_session)):
    from backend.app.services.contact_identity import verify
    return await verify(db, actor, data.phone, data.code)


@router.post('/citizen/contact/email')
async def email_verify(actor=Depends(principal), db=Depends(get_db_session)):
    from backend.app.services.contact_identity import verify
    return await verify(db, actor, None, None)


from fastapi import WebSocket


@router.websocket('/webhooks/exotel')
async def voice_stream(ws: WebSocket):
    from backend.app.services.calling_agent import ready, stream
    if not ready():
        import logging
        logging.getLogger(__name__).warning('exotel stage=not_configured')
        await ws.close()
        return
    await stream(ws)


@router.post('/citizen/contact/call')
async def call_code(response: Response, purpose: str=Query("register",pattern="^(register|status)$"), language: str|None=Query(None,pattern="^(en|hi|mr|gu|te)$"), actor=Depends(principal), db=Depends(get_db_session)):
    from backend.app.services.calling_agent import authorize
    response.headers['Cache-Control']='no-store'
    return await authorize(db,actor,language,purpose)


@router.post('/webhooks/n8n/operations')
async def operations(request: Request, db=Depends(get_db_session)):
    import hmac
    import os
    from backend.app.services.n8n_operations import daily
    from backend.app.agents.tracing import trace_step
    token = os.getenv('N8N_OPERATIONS_TOKEN', '')
    if (not settings.live_channels or settings.isolated_demo_mode or len(token) < 32
            or token in (settings.n8n_callback_secret, settings.n8n_webhook_token)):
        raise HTTPException(404, 'Unavailable')
    if not hmac.compare_digest(request.headers.get('authorization', '').encode(), ('Bearer '+token).encode()):
        raise HTTPException(403, 'Forbidden')
    with trace_step('n8n_operations'):
        async with db.begin():
            await daily(db)
    return {'completed': True}


@router.get('/admin/voice/summary')
async def voice_summary(response: Response, actor=Depends(principal), db=Depends(get_db_session)):
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import select, func
    from backend.app.models.registry import AuditLog
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403, 'Administrator permission required')
    response.headers['Cache-Control']='no-store'
    counts=dict(started=0, registered=0, status_played=0, incomplete=0)
    rows=await db.execute(select(AuditLog.action,func.count()).where(
        AuditLog.subject_type=='voice_call',
        AuditLog.created_at>=datetime.now(timezone.utc)-timedelta(days=1),
        AuditLog.action.in_(['voice.'+key for key in counts])).group_by(AuditLog.action))
    for action,total in rows:
        counts[action.removeprefix('voice.')]=total
    return counts
