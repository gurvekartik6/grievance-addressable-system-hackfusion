"""Provider-authenticated, bounded webhook processing; no raw body persistence.
Only signed delivery observations and narrowly scoped inbound consent commands.
"""
from datetime import datetime,timedelta,timezone
from uuid import uuid5,NAMESPACE_URL
from hashlib import sha256
import hmac
import json
from urllib.parse import parse_qs,urlsplit
from fastapi import HTTPException
from sqlalchemy import select,text
from backend.app.services.action_audit import automated_event
from backend.app.core.config import settings
from backend.app.models.registry import IdempotencyRecord,Notification,OutboxEvent
from backend.app.services.channel_consent import inbound_phone,normalized,service_number,verification_ready

MAX_BYTES=131072
SCOPE='communication:provider_status'
TERMINAL={'delivered','failed'}

async def bounded_body(request):
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>MAX_BYTES:raise HTTPException(413,'Webhook too large')
    return bytes(raw)

def enabled(secret):
    if not settings.live_channels or not secret:raise HTTPException(404,'Unavailable')

def invalid():return HTTPException(403,'Invalid webhook signature')

def json_object(raw):
    try:
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError()
        return data
    except (ValueError,UnicodeError,RecursionError):raise HTTPException(400,'Invalid webhook payload') from None

def verify_resend(raw,headers):
    enabled(settings.resend_webhook_secret)
    from svix.webhooks import Webhook,WebhookVerificationError
    try:
        return Webhook(settings.resend_webhook_secret).verify(raw,{
            'svix-id':headers.get('svix-id',''),'svix-timestamp':headers.get('svix-timestamp',''),
            'svix-signature':headers.get('svix-signature','')})
    except (WebhookVerificationError,ValueError,TypeError):raise invalid() from None

def verify_meta(raw,headers):
    enabled(settings.whatsapp_app_secret)
    expected='sha256='+hmac.new(settings.whatsapp_app_secret.encode(),raw,sha256).hexdigest()
    if not hmac.compare_digest(expected,headers.get('x-hub-signature-256','')):raise invalid()
    return json_object(raw)

def verify_twilio(raw,headers):
    enabled(settings.twilio_auth_token)
    if not verification_ready('sms'):raise HTTPException(404,'Unavailable')
    from twilio.request_validator import RequestValidator
    url=settings.twilio_webhook_url
    try:
        u=urlsplit(url)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError()
        fields=parse_qs(raw.decode('utf-8'),keep_blank_values=True,strict_parsing=True,max_num_fields=128)
        if any(len(v)!=1 for v in fields.values()):raise ValueError()
        fields={k:v[0] for k,v in fields.items()}
    except (ValueError,UnicodeError):raise HTTPException(400,'Invalid webhook payload') from None
    if not RequestValidator(settings.twilio_auth_token).validate(url,fields,headers.get('x-twilio-signature','')):raise invalid()
    if fields.get('AccountSid')!=settings.twilio_account_sid:raise invalid()
    return fields

def receipt_key(channel,receipt):
    return sha256(f'{channel}:{receipt}'.encode()).hexdigest()

async def receipt_lock(db,channel,receipt):
    key=receipt_key(channel,receipt)
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:scope),hashtext(:key))'),{'scope':SCOPE,'key':key})
    return key

async def receipt_row(db,key):
    return await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,
        IdempotencyRecord.idempotency_key==key).execution_options(populate_existing=True))

def apply_terminal(notification,state):
    if notification.status not in TERMINAL and state in TERMINAL:
        notification.status=state
        notification.last_error='Provider reported non-delivery' if state=='failed' else None

async def observe(db,channel,receipt,state):
    if channel not in ('email','sms','whatsapp') or state not in TERMINAL or not isinstance(receipt,str) or not receipt or len(receipt)>180:return
    key=await receipt_lock(db,channel,receipt)
    row=await receipt_row(db,key)
    # First terminal callback wins; later duplicate or conflicting events cannot regress state.
    if not row:
        db.add(IdempotencyRecord(scope=SCOPE,idempotency_key=key,request_hash=key,status=state,
            resource_type='provider_observation',response_snapshot={},expires_at=datetime.now(timezone.utc)+timedelta(days=30)))
    else:state=row.status
    # Explicit flush is required because application sessions disable autoflush.
    await db.flush()
    from backend.app.services.live_communication import EVENT
    n=await db.scalar(select(Notification).where(Notification.channel==channel,Notification.provider_reference==receipt,
        select(OutboxEvent.id).where(OutboxEvent.aggregate_id==Notification.id,
            OutboxEvent.aggregate_type=='notification',OutboxEvent.event_type==EVENT).exists()).limit(1).with_for_update())
    if n and n.status in ('provider_accepted','delivered','failed'):
        record_terminal(db,n,state)
    if channel == 'email':
        receipt_event = await db.scalar(select(OutboxEvent).where(
            OutboxEvent.event_type == 'citizen.email_receipt',
            OutboxEvent.payload['provider_receipt_key'].as_string() == key,
        ).limit(1).with_for_update())
        if receipt_event and receipt_event.status == 'published':
            receipt_event.payload = {**receipt_event.payload, 'delivery_status': state}

def record_terminal(db,n,state):
    prior=n.status
    apply_terminal(n,state)
    if prior!=n.status:
        db.add(automated_event(actor_type='AI_SYSTEM',action_name='communication.provider_'+n.status,
            subject_type='notification',subject_id=n.id,policy_outcome='signed_provider_evidence',
            sanitized_summary='Signed provider terminal delivery observation recorded; no citizen confirmation inferred.',
            outcome='success' if n.status=='delivered' else 'failed'))
        # Independent privacy-minimal event; does not participate in provider sending.
        from backend.app.services.n8n_delivery_status import EVENT as DELIVERY_STATUS_EVENT
        from backend.app.models.registry import OutboxEvent
        event_id=uuid5(NAMESPACE_URL,f'jansahayak:n8n-delivery-status:{n.id}:{n.status}')
        db.add(OutboxEvent(id=event_id,aggregate_type='notification',aggregate_id=n.id,event_type=DELIVERY_STATUS_EVENT,payload={
            'event_type':DELIVERY_STATUS_EVENT,'event_id':str(event_id),'dispatch_id':str(n.id),
            'channel':n.channel,'agent':n.channel+'_agent','status':'SUCCEEDED' if n.status=='delivered' else 'FAILED',
            'occurred_at':datetime.now(timezone.utc).isoformat()}))

async def apply_early_observation(db,n,channel,receipt):
    key=await receipt_lock(db,channel,receipt)
    row=await receipt_row(db,key)
    if row:record_terminal(db,n,row.status)

async def inbound_once(db,channel,message_id,sender=None,body=None,attachment=None):
    if not isinstance(message_id,str) or not message_id or len(message_id)>180:return
    from sqlalchemy.dialects.postgresql import insert
    key=receipt_key(channel,message_id)
    claimed=await db.scalar(insert(IdempotencyRecord).values(scope='communication:inbound:'+channel,idempotency_key=key,
        request_hash=key,status='completed',response_snapshot={},
        expires_at=datetime.now(timezone.utc)+timedelta(days=30)).on_conflict_do_nothing(
            index_elements=['scope','idempotency_key']).returning(IdempotencyRecord.id))
    if claimed:
        if channel in ('sms','whatsapp'):await inbound_phone(db,channel,sender,body)
        from backend.app.services.external_intake import receive
        await receive(db,channel,sender,body,key,attachment=attachment)

async def resend_event(db,event):
    if not isinstance(event,dict):return
    data=event.get('data')
    if not isinstance(data,dict):return
    kind=event.get('type')
    if not isinstance(kind,str):return
    state={'email.delivered':'delivered','email.bounced':'failed','email.failed':'failed','email.suppressed':'failed'}.get(kind)
    if state:await observe(db,'email',data.get('email_id'),state)
    if kind=='email.received':
        # Provider fetch is performed before the transaction; sender header alone never authenticates.
        incoming=event.get('_verified_intake') or {}
        await inbound_once(db,'email',data.get('email_id'),incoming.get('sender'),incoming.get('text'))

async def meta_event(db,event):
    if event.get('object')!='whatsapp_business_account':return
    entries=event.get('entry')
    if not isinstance(entries,list):return
    observations=[];messages_to_process=[]
    for entry in entries[:50]:
        if not isinstance(entry,dict):continue
        changes=entry.get('changes',[])
        if not isinstance(changes,list):continue
        for change in changes[:50]:
            if not isinstance(change,dict) or change.get('field')!='messages':continue
            value=change.get('value')
            if not isinstance(value,dict):continue
            metadata=value.get('metadata')
            if not isinstance(metadata,dict) or metadata.get('phone_number_id')!=settings.whatsapp_phone_number_id:continue
            statuses=value.get('statuses',[])
            if isinstance(statuses,list):
                for status in statuses[:100]:
                    if not isinstance(status,dict):continue
                    raw_state=status.get('status');receipt=status.get('id')
                    if not isinstance(raw_state,str) or not isinstance(receipt,str):continue
                    state={'delivered':'delivered','read':'delivered','failed':'failed'}.get(raw_state)
                    if state:observations.append((receipt,state))
            messages=value.get('messages',[])
            if isinstance(messages,list):
                for msg in messages[:100]:
                    if not isinstance(msg,dict) or msg.get('type') not in ('text','image','location'):continue
                    kind=msg['type']
                    if not isinstance(msg.get(kind),dict):continue
                    message_id=msg.get('id');sender=msg.get('from')
                    if not isinstance(message_id,str) or not isinstance(sender,str):continue
                    messages_to_process.append((sender,message_id,msg['text'].get('body') if kind=='text' else '',None if kind=='text' else {'provider':'meta','type':kind,kind:msg[kind]}))
    # A batch can hold multiple transaction locks. Acquire receipt locks in
    # stable order, then account/channel locks in normalized account order.
    from backend.app.services.channel_consent import unique_owner
    for receipt,state in sorted(observations,key=lambda item:item[0]):
        await observe(db,'whatsapp',receipt,state)
    def owner_key(item):
        sender=normalized('whatsapp',item[0])
        return (str(unique_owner('whatsapp',sender) or ''),sender or '')
    for sender,message_id,body,attachment in sorted(messages_to_process,key=owner_key):
        await inbound_once(db,'whatsapp',message_id,sender,body,attachment=attachment)

async def twilio_event(db,fields):
    if fields.get('Body') is not None:
        if str(fields.get('To','')).startswith('whatsapp:'):
            if settings.twilio_whatsapp_from and fields['To']=='whatsapp:'+settings.twilio_whatsapp_from:
                from backend.app.services.whatsapp_sandbox import active, confirm_inbound
                if active():
                    await confirm_inbound(db,fields)
                await inbound_once(db,'whatsapp',fields.get('MessageSid'),
                                   str(fields.get('From','')).removeprefix('whatsapp:'),fields.get('Body'),
                                   attachment=fields if fields.get('NumMedia','0')!='0' or fields.get('Latitude') or fields.get('Longitude') else None)
            return True
        if normalized('sms',fields.get('To'))!=service_number('sms'):return True
        await inbound_once(db,'sms',fields.get('MessageSid'),fields.get('From'),fields.get('Body'))
        return True
    channel='whatsapp' if str(fields.get('To','')).startswith('whatsapp:') else 'sms'
    state={'read':'delivered','delivered':'delivered','undelivered':'failed','failed':'failed'}.get(fields.get('MessageStatus'))
    if state:
        sid=fields.get('MessageSid')
        await observe(db,channel,sid,state)
        if channel=='whatsapp' and fields.get('MessageStatus')=='read' and sid:
            row=await receipt_row(db,await receipt_lock(db,channel,sid))
            if row and row.status=='delivered' and not (row.response_snapshot or {}).get('read_at'):
                row.response_snapshot={'read_at':datetime.now(timezone.utc).isoformat()}
    return False
