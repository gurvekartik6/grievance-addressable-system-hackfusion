"""Opt-in external notifications. Claim before I/O; ambiguous sends never auto-retry.
Only operator-approved account bindings; no synthetic addresses or complaint contents.
"""
import asyncio
import logging
import json
import re
from datetime import datetime,timezone,timedelta
from base64 import b64encode
from urllib.parse import urlsplit, urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from uuid import uuid5,NAMESPACE_URL,UUID
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from backend.app.services.action_audit import automated_event
from backend.app.services import whatsapp_sandbox as sandbox
from backend.app.core.config import settings
from backend.app.models.registry import Grievance,GrievanceCategory,Notification,OutboxEvent,User,Citizen,Assignment,UserRole,RolePermission,Permission

logger=logging.getLogger(__name__)

EVENT='communication.live'
EVENTS=frozenset({'lifecycle.resolution_proposed','execution.assignment_acknowledged','execution.assignment_unavailable','grievance.submitted','execution.officer_designated','execution.officer_reassigned','execution.sla_alert','execution.sla_escalated','lifecycle.resolved','lifecycle.reopened','lifecycle.clarification_requested','lifecycle.closed'})
ASSIGNMENTS=frozenset({'execution.officer_designated','execution.officer_reassigned'})

WORKFLOW_EVENTS=EVENTS | {'execution.assignment_acknowledged','execution.assignment_unavailable',
    'execution.sla_alert','execution.sla_escalated','lifecycle.resolution_proposed','lifecycle.resolved'}

def eligible(g,c):
    from backend.app.agents.assistance import protected_description
    return bool(g and c and not (g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(getattr(g,'description',''))))

def destination(uid,channel):
    from backend.app.services.channel_consent import normalized
    raw=normalized(channel,settings.live_recipient_allowlist.get(str(uid),{}).get(channel,''))
    if not raw:return None
    if channel=='email':
        if not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',raw):return None
        if raw.lower().endswith(('.invalid','.example','.test','.localhost','@example.com','@example.org','@example.net')):return None
        return raw if settings.resend_api_key and settings.resend_from_email else None
    if channel=='sms':
        return raw if sms_ready() and re.fullmatch(r'\+[1-9]\d{7,14}',raw) else None
    if channel=='whatsapp':
        if not re.fullmatch(r'\+[1-9]\d{7,14}',raw):return None
        if not all((settings.whatsapp_access_token,settings.whatsapp_phone_number_id,settings.whatsapp_graph_version,settings.whatsapp_template_name)):return None
        if not re.fullmatch(r'\d+',settings.whatsapp_phone_number_id) or not re.fullmatch(r'v\d+\.\d+',settings.whatsapp_graph_version):return None
        return raw[1:]
    return None

def sms_ready():
    return bool(re.fullmatch(r'AC[0-9a-fA-F]{32}',settings.twilio_account_sid)
        and re.fullmatch(r'SK[0-9a-fA-F]{32}',settings.twilio_api_key_sid)
        and re.fullmatch(r'MG[0-9a-fA-F]{32}',settings.twilio_messaging_service_sid)
        and settings.twilio_api_key_secret)

def n8n_ready():
    try:
        url=urlsplit(settings.n8n_webhook_url)
        return bool(url.scheme=='https' and url.hostname and not url.username and not url.password
                    and not url.fragment and url.port in (None,443) and settings.n8n_webhook_token
                    and (not settings.n8n_outbox_mode or (len(settings.n8n_callback_secret)>=32
                    and settings.n8n_callback_secret!=settings.n8n_webhook_token)))
    except ValueError:
        return False

def configured_channels():
    """Configuration presence only; never evidence of a successful delivery."""
    return {
        'email':bool(settings.resend_api_key and settings.resend_from_email),
        'whatsapp':bool((settings.twilio_content_templates or sandbox.active()) and sms_ready()) if settings.twilio_whatsapp_from else bool(settings.whatsapp_access_token and re.fullmatch(r'\d+',settings.whatsapp_phone_number_id)
            and re.fullmatch(r'v\d+\.\d+',settings.whatsapp_graph_version) and settings.whatsapp_template_name),
        'sms':sms_ready(),
        'n8n':n8n_ready(),
    }

async def enqueue_live(db,event,g,c,*,citizen_id=None,user_id=None):
    extra = sandbox.active() and citizen_id and event.event_type in sandbox.EXTRA_EVENTS
    if not settings.live_channels or not eligible(g,c) or (event.event_type not in EVENTS and not extra):
        logger.info('email_agent stage=enqueue_skipped reason=%s', 'live_disabled' if not settings.live_channels else 'event_ineligible')
        return
    citizen=await db.get(Citizen,citizen_id) if citizen_id else None
    uid=user_id or (citizen.user_id if citizen else None)
    user=await db.get(User,uid) if uid else None
    if not user or not user.is_active or user.is_service_account:
        logger.info('email_agent stage=enqueue_skipped reason=account_ineligible')
        return
    for channel in ('email','whatsapp','sms'):
        if extra and channel!='whatsapp':continue
        if channel=='sms' and (not citizen_id or user_id):continue
        if channel=='whatsapp' and (not citizen_id or user_id) and not (sandbox.active() and user_id and not citizen_id):continue
        if channel=='whatsapp' and user_id and not await staff_delivery_allowed(db,uid,g,c,event.event_type):continue
        if citizen_id and channel=='email' and event.event_type=='grievance.submitted':
            continue  # dedicated receipt owns this delivery
        from backend.app.services.channel_consent import allowed, outbound_target
        target=await outbound_target(db,uid,channel) if configured_channels()[channel] else None
        authorized=bool(target and await allowed(db,uid,channel))
        if authorized:
            from backend.app.services.channel_consent import fingerprint
            await enqueue(db,event,g,channel,citizen_id=citizen_id,user_id=user_id,binding=fingerprint(channel,target))
        elif channel=='email':
            logger.info('email_agent stage=enqueue_skipped reason=%s', 'provider_not_configured' if not configured_channels()['email'] else 'destination_unavailable' if not target else 'consent_unavailable')

async def enqueue_n8n(db,event,g,c):
    if settings.live_channels and eligible(g,c) and event.event_type in (WORKFLOW_EVENTS if settings.n8n_lifecycle_events else ASSIGNMENTS) and n8n_ready():
        # Single dispatch per assignment event, not one per staff recipient.
        await enqueue(db,event,g,'n8n')

async def enqueue(db,event,g,channel,*,citizen_id=None,user_id=None,binding=None):
    route={}
    if channel=='n8n' and settings.n8n_outbox_mode:
        meta=event.payload or {}
        kind=event.event_type
        if kind=='grievance.submitted' and meta.get('origin') in ('exotel','offline'):
            kind=meta['origin']+'.submitted'
        elif kind=='execution.sla_alert' and meta.get('status')=='breached':
            kind='execution.sla_breached'
        elif kind=='execution.sla_escalated':
            kind='execution.sla_escalated'
        route={'workflow_kind':kind}
    nid=uuid5(NAMESPACE_URL,f'jansahayak:live:{event.id}:{channel}:{citizen_id or user_id or "workflow"}')
    row=await db.scalar(insert(Notification).values(id=nid,citizen_id=citizen_id,recipient_user_id=user_id,channel=channel,template_key=event.event_type,status='pending',payload={**route,'simulated':False,'event_id':str(event.id),'grievance_id':str(g.id),**({'binding':binding} if binding else {})}).on_conflict_do_nothing(index_elements=['id']).returning(Notification.id))
    if row:
        dispatch = OutboxEvent(aggregate_type='notification',aggregate_id=nid,event_type=EVENT,payload={'notification_id':str(nid)})
        # Signed journal completion can release these messages early. A missing
        # callback must not indefinitely block a time-sensitive notification.
        if (channel!='n8n' and settings.n8n_coordinate_notifications and settings.n8n_lifecycle_events
                and settings.n8n_callback_secret and n8n_ready() and event.event_type in WORKFLOW_EVENTS):
            dispatch.available_at = datetime.now(timezone.utc)+timedelta(seconds=60)
        db.add(dispatch)
    if channel=='email':logger.info('email_agent stage=%s notification_id=%s', 'queued' if row else 'deduplicated',nid)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def post_json(url,headers,body):
    return post_body(url,headers,json.dumps(body).encode(),'application/json')

def post_body(url,headers,body,content_type):
    req=Request(url,data=body,headers={'Content-Type':content_type,**headers},method='POST')
    with build_opener(NoRedirect()).open(req,timeout=10) as response:
        raw=response.read(65537)
        if len(raw)>65536:raise ValueError('Oversized provider response')
        result=json.loads(raw)
        if not isinstance(result,dict):raise ValueError('Invalid provider response')
        return result

def send(channel,target,event,nid,event_id,reply=None,*,language='en',citizen=False,details=None,staff_role=None):
    from backend.app.agents.tracing import trace_step
    stage = {'email':'email_agent','sms':'sms_agent','whatsapp':'whatsapp_agent'}.get(channel,'provider_dispatch')
    provider = {'email':'resend','sms':'twilio','whatsapp':'twilio' if settings.twilio_whatsapp_from else 'meta','n8n':'n8n'}.get(channel)
    with trace_step(stage, model='notification-adapter', provider=provider,
                    rationale='Authorized channel dispatch; destination, message and provider receipt excluded.'):
        return _send(channel,target,event,nid,event_id,reply,language=language,citizen=citizen,details=details,staff_role=staff_role)


def _send(channel,target,event,nid,event_id,reply=None,*,language='en',citizen=False,details=None,staff_role=None):
    if channel=='email':
        from backend.app.services.email_agent import compose
        message=compose(event,language,citizen=citizen,reply=reply,details=details,staff_role=staff_role)
        from backend.app.services.resend_client import send_email
        return send_email(target,message,nid)
    if channel=='whatsapp' and not settings.twilio_whatsapp_from:
        if reply:
            result=post_json('https://graph.facebook.com/'+settings.whatsapp_graph_version+'/'+settings.whatsapp_phone_number_id+'/messages',{'Authorization':'Bearer '+settings.whatsapp_access_token},{'messaging_product':'whatsapp','to':target,'type':'text','text':{'body':reply}})
            return result['messages'][0]['id']
        result=post_json('https://graph.facebook.com/'+settings.whatsapp_graph_version+'/'+settings.whatsapp_phone_number_id+'/messages',{'Authorization':'Bearer '+settings.whatsapp_access_token},{'messaging_product':'whatsapp','to':target,'type':'template','template':{'name':settings.whatsapp_template_name,'language':{'code':settings.whatsapp_template_language}}})
        return result['messages'][0]['id']
    if channel=='whatsapp' and sandbox.active() and not reply:
        raise ValueError('Sandbox requires a session message')
    if channel in ('sms','whatsapp'):
        if not sms_ready() or not isinstance(target,str) or not re.fullmatch(r'\+[1-9]\d{7,14}',target):
            raise ValueError('SMS is not configured or authorized')
        auth=b64encode((settings.twilio_api_key_sid+':'+settings.twilio_api_key_secret).encode()).decode()
        url='https://api.twilio.com/2010-04-01/Accounts/'+settings.twilio_account_sid+'/Messages.json'
        from backend.app.services.channel_consent import verification_ready
        from backend.app.services.phone_agents import sms_agent, whatsapp_agent
        fields = (whatsapp_agent(target, settings.twilio_whatsapp_from, settings.twilio_content_templates,
                                 language, event, reply) if channel=='whatsapp' else
                  {'To':target,'MessagingServiceSid':settings.twilio_messaging_service_sid,
                   'Body':reply or sms_agent(event,language)})
        if verification_ready('sms'):fields['StatusCallback']=settings.twilio_webhook_url
        body=urlencode(fields).encode()
        result=post_body(url,{'Authorization':'Basic '+auth},body,'application/x-www-form-urlencoded')
        sid=result.get('sid')
        if not isinstance(sid,str) or not re.fullmatch(r'SM[0-9a-fA-F]{32}',sid) or result.get('status') not in ('accepted','queued','sending','sent','delivered'):
            raise ValueError('Unverified SMS acknowledgement')
        return sid
    if channel=='n8n':
        headers={'User-Agent':'JanSahayak-Workflow/1.0','Accept':'application/json','Authorization':'Bearer '+settings.n8n_webhook_token,'Idempotency-Key':str(nid)}
        if settings.n8n_outbox_mode:
            from backend.app.services.n8n_completion import completion_headers
            headers.update(completion_headers(nid,event_id))
        result=post_json(settings.n8n_webhook_url,headers,
                         {'event_id':event_id,'dispatch_id':str(nid),'event_type':event})
        if result.get('accepted') is not True or result.get('dispatch_id')!=str(nid):raise ValueError('Unverified workflow acknowledgement')
        return result['dispatch_id']
    raise ValueError('Unsupported provider')

async def staff_delivery_allowed(db, uid, g, c, event_type):
    """Recheck current scoped grants immediately before claiming a send."""
    if not c.responsible_department_id:
        return False
    if event_type in ASSIGNMENTS:
        capabilities=('execution:write',)
    elif event_type in ('execution.sla_alert','execution.assignment_unavailable'):
        capabilities=('review:decide','execution:write','intelligence:admin')
    elif event_type=='lifecycle.reopened':
        capabilities=('intelligence:admin',)
    elif event_type in ('grievance.submitted','lifecycle.resolution_proposed','execution.assignment_acknowledged'):
        capabilities=('department:manage',)
    else:
        return False
    from backend.app.core.auth import Principal
    rows=(await db.execute(select(Permission.code,UserRole.scope_department_id)
        .select_from(UserRole).join(RolePermission,RolePermission.role_id==UserRole.role_id)
        .join(Permission,Permission.id==RolePermission.permission_id)
        .where(UserRole.user_id==uid))).all()
    if not settings.isolated_demo_mode:
        from backend.app.models.registry import Role
        from backend.app.services.staff_roles import LEGACY
        if await db.scalar(select(UserRole.id).join(Role,Role.id==UserRole.role_id).where(
                UserRole.user_id==uid,Role.code.in_(LEGACY)).limit(1)):
            return False
    actor=Principal(frozenset(tuple(row) for row in rows),uid)
    if not any(actor.allows(cap,c.responsible_department_id) for cap in capabilities):
        return False
    if event_type in ASSIGNMENTS or any(code=='field:assigned_only' for code,_ in rows):
        return bool(await db.scalar(select(Assignment.id).where(
            Assignment.grievance_id==g.id,Assignment.department_id==c.responsible_department_id,
            Assignment.assignee_user_id==uid,Assignment.status=='assigned').limit(1)))
    return True


def record_dispatch(db,n,stage,reason):
    """Fixed metadata audit, atomically committed with delivery state."""
    summaries={
        'claimed':'Authorized provider dispatch claimed; outcome remains uncertain until evidence arrives.',
        'blocked':'Provider dispatch blocked by current authorization or configuration.',
        'rate_limited':'Provider explicitly rate limited dispatch; bounded retry policy applied.',
        'provider_accepted':'Provider acknowledged dispatch; final delivery or workflow completion is not inferred.',
    }
    if n.channel=='n8n':logger.info('n8n stage=%s dispatch_id=%s reason=%s',stage,n.id,reason)
    if n.channel=='whatsapp':logger.info('whatsapp_agent stage=%s notification_id=%s reason=%s',stage,n.id,reason)
    if n.channel=='email':logger.info('email_agent stage=%s notification_id=%s reason=%s',stage,n.id,reason)
    audit=automated_event(actor_type='AI_SYSTEM',action_name='communication.'+stage,subject_type='notification',
        subject_id=n.id,policy_outcome=reason,sanitized_summary=summaries[stage],
        outcome={'claimed':'pending','blocked':'blocked','rate_limited':'failed','provider_accepted':'success'}[stage])
    audit.run.agent_name=n.channel+'_agent'
    audit.run.trace_id=n.id.hex
    db.add(audit)

async def _workflow_failure(factory,eid,nid,attempt,reason):
    from backend.app.services.n8n_diagnostics import remember_failure
    logger.warning('n8n stage=dispatch_error dispatch_id=%s attempt=%s reason=%s',nid,attempt,reason)
    async with factory() as db, db.begin():
        event=await db.get(OutboxEvent,eid,with_for_update=True)
        notification=await db.get(Notification,nid,with_for_update=True)
        remember_failure(event,notification,reason,attempt)


async def process_live_one(factory):
    if not settings.live_channels:return False
    async with factory() as db:
        async with db.begin():
            event=await db.scalar(select(OutboxEvent).where(OutboxEvent.event_type==EVENT,OutboxEvent.status=='pending',OutboxEvent.available_at<=datetime.now(timezone.utc)).order_by(OutboxEvent.created_at,OutboxEvent.id).limit(1).with_for_update(skip_locked=True))
            if not event:return False
            n=await db.get(Notification,event.aggregate_id)
            if event.aggregate_type!='notification' or not n:
                event.status='dead_letter';event.last_error='Notification missing';return True
            if n.status!='pending':
                event.status='dead_letter';event.last_error='Dispatch already claimed';return True
            payload=n.payload or {}
            sandbox_send=n.channel=='whatsapp' and sandbox.active()
            reply=None
            language='en'
            citizen_email=False
            email_details=None
            staff_role=None
            if payload.get('external_reply') is True:
                from backend.app.services.external_intake import reply_allowed,prompt
                target=await reply_allowed(db,n)
                allowed=bool(target and payload.get('simulated') is False)
                if allowed:
                    language=payload.get('language','en')
                    reply=prompt(payload['prompt'],language,payload.get('suggestions'))
            else:
                try:
                    grievance_id=UUID(str(payload['grievance_id']))
                    source_event_id=UUID(str(payload['event_id']))
                except (ValueError,TypeError,KeyError):
                    n.status='failed';n.last_error='Invalid delivery metadata';event.status='dead_letter';event.last_error=n.last_error;return True
                source_event=await db.get(OutboxEvent,source_event_id)
                if not source_event or source_event.aggregate_type!='grievance' or source_event.aggregate_id!=grievance_id or source_event.event_type!=n.template_key:
                    n.status='failed';n.last_error='Delivery event mismatch';event.status='dead_letter';event.last_error=n.last_error;return True
                g=await db.get(Grievance,grievance_id)
                c=await db.get(GrievanceCategory,g.category_id) if g else None
                citizen=await db.get(Citizen,n.citizen_id) if n.citizen_id else None
                uid=n.recipient_user_id or (citizen.user_id if citizen else None)
                user=await db.get(User,uid) if uid else None
                language=getattr(user,'preferred_language','en') if user else 'en'
                citizen_email=bool(n.citizen_id and not n.recipient_user_id)
                target=destination(uid,n.channel) if user and user.is_active and not user.is_service_account else None
                if n.channel in ('sms','whatsapp','email') and user and user.is_active and not user.is_service_account and configured_channels()[n.channel]:
                    from backend.app.services.channel_consent import outbound_target
                    target=await outbound_target(db,uid,n.channel)
                if target:
                    from backend.app.services.channel_consent import allowed, outbound_target
                    from backend.app.services.channel_consent import fingerprint
                    if not await allowed(db,uid,n.channel,claim=True):target=None
                    elif payload.get('binding') and payload['binding']!=fingerprint(n.channel,target):target=None
                    elif target!=await outbound_target(db,uid,n.channel):target=None
                if n.citizen_id and (not g or g.citizen_id!=n.citizen_id or n.recipient_user_id is not None):target=None
                if n.recipient_user_id and (n.channel not in ('email','whatsapp') or (n.channel=='whatsapp' and not sandbox_send) or not g or not c or not await staff_delivery_allowed(db,uid,g,c,n.template_key)):target=None
                allowed=eligible(g,c) and (n.template_key in EVENTS or (sandbox_send and n.template_key in sandbox.EXTRA_EVENTS)) and payload.get('simulated') is False and ((n.channel=='n8n' and n.template_key in WORKFLOW_EVENTS and n.citizen_id is None and n.recipient_user_id is None and n8n_ready()) or bool(target))
            if sandbox_send and allowed:
                from backend.app.services.channel_consent import verification_ready
                allowed = bool(verification_ready('whatsapp') and (payload.get('external_reply') is True or payload.get('binding')))
                if allowed and not await sandbox.window_open(db,target):
                    n.status='failed';n.last_error='WhatsApp conversation window closed'
                    event.status='dead_letter';event.last_error=n.last_error
                    record_dispatch(db,n,'blocked','whatsapp_window_closed')
                    return True
            if not allowed:
                n.status='failed';n.last_error='Delivery not authorized or configured';event.status='dead_letter';event.last_error=n.last_error
                record_dispatch(db,n,'blocked','authorization_or_configuration');return True
            if (n.channel=='email' or sandbox_send) and not payload.get('external_reply'):
                from backend.app.models.registry import Department, Role
                if n.recipient_user_id:
                    roles=(await db.scalars(select(Role.code).join(UserRole,UserRole.role_id==Role.id).where(UserRole.user_id==uid))).all()
                    recognized=set(roles) & {'demo_admin','staff_department','staff_officer','staff_restricted_officer'}
                    if len(recognized)==1:
                        staff_role=next(iter(recognized))
                department=await db.get(Department,c.responsible_department_id) if c.responsible_department_id else None
                email_details={'Tracking ID':g.public_reference,'Department':department.name if department else None,
                    'Category':c.name,'Status':g.status,'Priority':g.priority,
                    'SLA deadline (UTC)':g.due_at.isoformat() if g.due_at else None}
                if sandbox_send:
                    reply=sandbox.message(n.template_key,language,g.public_reference,details=email_details,citizen=citizen_email,staff_role=staff_role)
            # Commit uncertain state BEFORE network I/O. A crash cannot cause automatic duplicate sends.
            n.status='delivery_unknown';n.attempt_count+=1;event.attempt_count+=1
            record_dispatch(db,n,'claimed','pending_provider_evidence')
            event.status='dead_letter';event.last_error='Delivery outcome unknown; reconcile with provider'
            attempt=n.attempt_count
            eid,nid,channel,kind,event_id=event.id,n.id,n.channel,n.template_key,payload['event_id']
            if channel=='n8n' and settings.n8n_outbox_mode:
                kind=payload.get('workflow_kind',kind)
    try:
        from backend.app.agents.tracing import trace_step
        stage={'whatsapp':'whatsapp_dispatch','sms':'sms_dispatch','email':'email_dispatch',
               'n8n':'n8n_dispatch'}.get(channel,'provider_dispatch')
        with trace_step(stage,UUID(str(nid)).hex,model='notification-adapter',
                        provider={'email':'resend','sms':'twilio','n8n':'n8n','whatsapp':'twilio' if sandbox_send else 'meta'}.get(channel),
                        rationale='Dispatch authorized notification; provider acceptance does not establish delivery.'):
            if channel=='email':
                receipt=await asyncio.to_thread(send,channel,target,kind,nid,event_id,reply,language=language,citizen=citizen_email,details=email_details,staff_role=staff_role)
            elif channel in ('sms','whatsapp'):
                receipt=await asyncio.to_thread(send,channel,target,kind,nid,event_id,reply,language=language,citizen=citizen_email)
            else:
                receipt=await asyncio.to_thread(send,channel,target,kind,nid,event_id,reply) if reply else await asyncio.to_thread(send,channel,target,kind,nid,event_id)
        if not isinstance(receipt,str) or not receipt or len(receipt)>180:raise ValueError('Invalid provider receipt')
    except HTTPError as exc:
        if channel=='n8n':
            from backend.app.services.n8n_diagnostics import failure_reason
            await _workflow_failure(factory,eid,nid,attempt,failure_reason(exc))
            return True
        if sandbox_send and 400<=exc.code<500 and exc.code not in (408,429):
            async with factory() as db, db.begin():
                e=await db.get(OutboxEvent,eid,with_for_update=True)
                n=await db.get(Notification,nid,with_for_update=True)
                if e and n and n.status=='delivery_unknown':
                    n.status='failed'
                    n.last_error=e.last_error=f'Twilio HTTP {exc.code}'
                    record_dispatch(db,n,'blocked','twilio_rejection')
            return True
        if channel=='email':logger.warning('email_agent stage=provider_http_error notification_id=%s status=%s',nid,exc.code)
        # Only explicit rate-limit rejection from the named messaging providers is retried.
        # Transport failures and ambiguous workflow responses remain unknown.
        if channel in ('email','whatsapp','sms') and exc.code==429:
            try: delay=max(5,min(900,int(exc.headers.get('Retry-After','30'))))
            except (ValueError,TypeError,AttributeError): delay=30
            async with factory() as db, db.begin():
                e=await db.scalar(select(OutboxEvent).where(OutboxEvent.id==eid).with_for_update())
                n=await db.get(Notification,nid)
                if e and n and n.status=='delivery_unknown' and e.status=='dead_letter':
                    if e.attempt_count<5:
                        e.status='pending';n.status='pending'
                        e.available_at=datetime.now(timezone.utc)+timedelta(seconds=delay)
                    else:
                        n.status='failed'
                    e.last_error=n.last_error='Provider rate limit'
                    record_dispatch(db,n,'rate_limited','provider_rate_limit')
        return True
    except Exception as exc:
        if channel=='n8n':
            from backend.app.services.n8n_diagnostics import failure_reason
            await _workflow_failure(factory,eid,nid,attempt,failure_reason(exc))
            return True
        if channel=='email':logger.warning('email_agent stage=delivery_unknown notification_id=%s error_type=%s',nid,type(exc).__name__)
        # Durable claim already records uncertain outcome. Never retry ambiguous I/O.
        return True
    async with factory() as db:
        async with db.begin():
            e=await db.scalar(select(OutboxEvent).where(OutboxEvent.id==eid).with_for_update())
            # Receipt callbacks acquire receipt lock BEFORE notification row lock.
            if channel in ('email','sms','whatsapp'):
                from backend.app.services.provider_callbacks import receipt_lock
                await receipt_lock(db,channel,receipt)
            n=await db.scalar(select(Notification).where(Notification.id==nid).with_for_update())
            if not e or not n:return True
            if n.status in ('workflow_completed','workflow_failed'):return True
            if channel=='n8n' and settings.n8n_outbox_mode:
                # A response without the signed completion is not a successful execution.
                from backend.app.services.n8n_diagnostics import remember_failure
                remember_failure(e,n,'missing_signed_callback',attempt)
                logger.warning('n8n_missing_completion dispatch_id=%s',nid)
                return True
            now=datetime.now(timezone.utc)
            n.status='provider_accepted';n.provider_reference=receipt;n.sent_at=now;n.last_error=None
            if channel in ('email','sms','whatsapp'):
                from backend.app.services.provider_callbacks import apply_early_observation
                await apply_early_observation(db,n,channel,receipt)
            e.status='published';e.published_at=now;e.last_error=None
            record_dispatch(db,n,'provider_accepted','approved_channel')
    return True
