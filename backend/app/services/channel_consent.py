"""Account-scoped opt-in records; store only keyed destination fingerprints.
Phone verification proves possession via a signed inbound provider message.
Citizen outbound email requires verified OIDC consent; inbound and staff retain operator approval.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
import secrets
import re

from fastapi import HTTPException
from sqlalchemy import select, text, func
from backend.app.core.config import settings
from backend.app.models.registry import IdempotencyRecord, User

CHANNELS=('email','sms','whatsapp')
SCOPE='communication:consent'

def fingerprint(channel,target):
    if len(settings.communication_binding_secret)<32 or not target:
        return None
    return hmac.new(settings.communication_binding_secret.encode(),f'{channel}:{target}'.encode(),sha256).hexdigest()

def normalized(channel,value):
    if not isinstance(value,str):return None
    if channel=='email':
        from backend.app.services.staff_email import normalize_email
        return normalize_email(value)
    if channel not in ('sms','whatsapp'):return None
    value=value.strip()
    if channel=='whatsapp' and value.isdigit():value='+'+value
    return value if re.fullmatch(r'\+[1-9]\d{7,14}',value) else None

def approved_target(uid,channel):
    return normalized(channel,settings.live_recipient_allowlist.get(str(uid),{}).get(channel,''))

def unique_owner(channel,target):
    if not target:return None
    owners=[uid for uid,channels in settings.live_recipient_allowlist.items()
            if normalized(channel,channels.get(channel))==target]
    if len(owners)!=1:return None
    from uuid import UUID
    try:return UUID(owners[0])
    except (TypeError,ValueError):return None

async def outbound_target(db,uid,channel):
    """Resolve email from the issuer-bound account, not an environment map."""
    if channel=='email' and not settings.isolated_demo_mode:
        from backend.app.models.registry import ExternalIdentity, UserRole, Role
        email=await db.scalar(select(User.email).join(ExternalIdentity,ExternalIdentity.user_id==User.id)
            .join(UserRole,UserRole.user_id==User.id).join(Role,Role.id==UserRole.role_id)
            .where(User.id==uid,User.is_active.is_(True),User.is_service_account.is_(False),
                   ExternalIdentity.provider==settings.oidc_provider,Role.code.in_(('self_registered_citizen','staff_department','staff_officer','staff_restricted_officer','demo_admin'))).limit(1))
        target=normalized(channel,email)
        if target:
            other=await db.scalar(select(User.id).where(User.id!=uid,func.lower(User.email)==target.lower()).limit(1))
            return target if other is None else None
    if channel in ('sms','whatsapp') and not settings.isolated_demo_mode:
        from backend.app.services.contact_identity import bound
        phone=await db.scalar(select(User.phone_number).where(User.id==uid,User.is_active.is_(True),User.is_service_account.is_(False)))
        if await bound(db,uid,phone):return normalized(channel,phone)
        if channel=='whatsapp':
            from backend.app.services.whatsapp_sandbox import active
            if active():return None
    if channel=='email' and not settings.isolated_demo_mode:
        return None  # Never fall back to an operator map for production email.
    target=approved_target(uid,channel)
    return target if str(unique_owner(channel,target))==str(uid) else None

def key(uid,channel):return f'{uid}:{channel}'

async def lock(db,uid,channel):
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:scope),hashtext(:key))'),
        {'scope':SCOPE,'key':key(uid,channel)})

async def row_for(db,uid,channel):
    return await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,
        IdempotencyRecord.idempotency_key==key(uid,channel)).execution_options(populate_existing=True))

def state(row,target_hash):
    if not row:return 'not_enabled'
    if row.status=='revoked':return 'revoked'
    if not target_hash or row.request_hash!=target_hash:return 'not_enabled'
    if row.status=='verified':return 'verified'
    if row.status=='pending' and row.expires_at and row.expires_at>datetime.now(timezone.utc):return 'pending'
    return 'not_enabled'

async def allowed(db,uid,channel,*,claim=False):
    if not settings.live_channels or channel not in CHANNELS:return False
    if claim:await lock(db,uid,channel)
    target=await outbound_target(db,uid,channel)
    digest=fingerprint(channel,target)
    if not digest:return False
    row=await row_for(db,uid,channel)
    if row is not None:
        return state(row,digest)=='verified'
    # Operational staff notices use the verified, invitation-bound work identity.
    # Explicit preferences (including withdrawal or a changed binding) always win.
    # Citizen messaging and external intake still require explicit opt-in.
    if channel!='email' or settings.isolated_demo_mode:return False
    from backend.app.models.registry import AuditLog, UserRole, Role
    staff=await db.scalar(select(UserRole.id).join(Role,Role.id==UserRole.role_id)
        .where(UserRole.user_id==uid,Role.code.in_(('staff_department','staff_officer','staff_restricted_officer'))).limit(1))
    if not staff:return False
    return bool(await db.scalar(select(AuditLog.id).where(
        AuditLog.subject_type=='user',AuditLog.subject_id==uid,
        AuditLog.action.in_(('identity.staff_enrolled','identity.staff_email_bound'))).limit(1)))

def service_number(channel):
    if channel=='sms':return normalized(channel,settings.sms_service_number)
    if channel=='whatsapp':return normalized(channel,settings.twilio_whatsapp_from or settings.whatsapp_service_number)
    return None

def verification_ready(channel):
    if channel=='email':return True
    if channel=='whatsapp':
        if settings.twilio_whatsapp_from:return verification_ready('sms')
        return bool(settings.whatsapp_app_secret and settings.whatsapp_verify_token and service_number(channel))
    if channel=='sms':
        from urllib.parse import urlsplit
        try:
            u=urlsplit(settings.twilio_webhook_url)
            return bool(settings.twilio_auth_token and service_number(channel) and u.scheme=='https'
                and u.hostname and not u.username and not u.password and not u.query and not u.fragment
                and u.port in (None,443) and u.path==settings.api_v1_prefix+'/webhooks/twilio')
        except ValueError:return False
    return False

async def overview(db,uid):
    from backend.app.services.live_communication import configured_channels
    from backend.app.services import whatsapp_sandbox
    configured=configured_channels()
    output=[]
    for channel in CHANNELS:
        target=await outbound_target(db,uid,channel)
        ready=bool(settings.live_channels and configured[channel] and verification_ready(channel) and fingerprint(channel,target))
        row=await row_for(db,uid,channel)
        output.append({'channel':channel,'available':ready,'state':state(row,fingerprint(channel,target)),
            'service_number':service_number(channel) if ready else None})
        if channel=='whatsapp' and ready and whatsapp_sandbox.active():
            output[-1]['sandbox']=True
            output[-1]['window_open']=await whatsapp_sandbox.window_open(db,target)
    return {'live_enabled':settings.live_channels,'channels':output}

async def revoke_session(db,uid,channel):
    # Call under consent lock. Preserve the draft reference but invalidate the capability.
    from backend.app.services.external_intake import session_lock,get_session
    await session_lock(db,uid,channel)
    session=await get_session(db,uid,channel)
    if session:
        session.status='revoked';session.expires_at=None
        session.request_hash=sha256(secrets.token_bytes(32)).hexdigest()

async def change(db,actor,channel,enable):
    uid=actor.user_id
    if not uid or channel not in CHANNELS:raise HTTPException(403,'Permission denied')
    async with db.begin():
        await lock(db,uid,channel)
        row=await row_for(db,uid,channel)
        target=await outbound_target(db,uid,channel)
        digest=fingerprint(channel,target)
        now=datetime.now(timezone.utc)
        if not enable:
            if row:
                row.status='revoked';row.response_snapshot={};row.expires_at=None
            await revoke_session(db,uid,channel)
            return {'channel':channel,'state':'revoked'}
        from backend.app.services.live_communication import configured_channels
        if not settings.live_channels or not configured_channels()[channel] or not verification_ready(channel) or not digest:
            raise HTTPException(409,'Channel not available for this account')
        if channel=='email' and normalized(channel,getattr(actor,'verified_email',None))!=target:
            raise HTTPException(403,'A matching verified sign-in email is required')
        if state(row,digest)=='verified':return {'channel':channel,'state':'verified'}
        await revoke_session(db,uid,channel)
        from backend.app.services.contact_identity import bound
        if channel=='email' or await bound(db,uid,target):
            status='verified';snapshot={};expires=None;code=None
        else:
            # User sends this high-entropy, short-lived proof FROM the approved number.
            if row and row.status=='pending' and row.expires_at and row.expires_at>now:
                raise HTTPException(409,'Verification already pending. Wait for expiry or withdraw consent to restart.')
            code=secrets.token_urlsafe(18)
            status='pending';snapshot={'challenge_hash':sha256(code.encode()).hexdigest()};expires=now+timedelta(minutes=10)
        if row:
            row.request_hash=digest;row.status=status;row.response_snapshot=snapshot;row.expires_at=expires
        else:
            db.add(IdempotencyRecord(scope=SCOPE,idempotency_key=key(uid,channel),request_hash=digest,
                resource_type='user',resource_id=uid,status=status,response_snapshot=snapshot,expires_at=expires))
        result={'channel':channel,'state':status}
        if code:result['challenge']='VERIFY '+code;result['expires_at']=expires;result['service_number']=service_number(channel)
        return result

async def inbound_phone(db,channel,sender,body):
    """Only possession proof and withdrawal; never use inbound text as instructions."""
    sender=normalized(channel,sender)
    uid=unique_owner(channel,sender)
    if sender and not settings.isolated_demo_mode:
        owner=await db.scalar(select(User.id).where(User.phone_number==sender))
        if owner:uid=owner
    digest=fingerprint(channel,sender)
    if not uid or not digest or not isinstance(body,str) or len(body)>2000:return
    user=await db.get(User,uid)
    if not user or not user.is_active or user.is_service_account:return
    await lock(db,uid,channel)
    row=await row_for(db,uid,channel)
    if not row or row.request_hash!=digest:return
    command=body.strip()
    if command.upper() in ('STOP','UNSUBSCRIBE','CANCEL','END','QUIT'):
        row.status='revoked';row.response_snapshot={};row.expires_at=None
        await revoke_session(db,uid,channel)
    elif command.startswith('VERIFY ') and state(row,digest)=='pending':
        supplied=sha256(command[7:].encode()).hexdigest()
        expected=(row.response_snapshot or {}).get('challenge_hash','')
        if hmac.compare_digest(supplied,expected):
            row.status='verified';row.response_snapshot={};row.expires_at=None
