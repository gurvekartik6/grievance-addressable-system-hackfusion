"""Verified contact binding, independent of per-channel consent."""
import asyncio
import re
from base64 import b64encode
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.core.config import settings as cfg
from backend.app.models.registry import ExternalIdentity, User, IdempotencyRecord
from backend.app.services.channel_consent import fingerprint, lock, row_for, revoke_session
from backend.app.services.live_communication import post_body, post_json

SCOPE = 'citizen:verification'


async def identity(db, actor):
    from backend.app.models.registry import Role, UserRole
    if not actor.user_id or not actor.allows('citizen:self') or cfg.isolated_demo_mode:
        raise HTTPException(403, 'Citizen sign-in required')
    q = select(ExternalIdentity.subject).join(UserRole, UserRole.user_id == ExternalIdentity.user_id).join(
        Role, Role.id == UserRole.role_id).where(ExternalIdentity.user_id == actor.user_id,
        ExternalIdentity.provider == cfg.oidc_provider, Role.code == 'self_registered_citizen').distinct()
    subjects = (await db.scalars(q)).all()
    if len(subjects) != 1:
        raise HTTPException(403, 'A single citizen identity is required')
    return subjects[0]


async def record(db, key):
    return await db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope == SCOPE, IdempotencyRecord.idempotency_key == key))


async def bound(db, uid, phone):
    proof = await record(db, str(uid))
    return bool(phone and proof and proof.status == 'verified' and proof.request_hash == fingerprint('sms', phone))


def verify_request(phone, code, sid):
    auth = b64encode(f'{cfg.twilio_api_key_sid}:{cfg.twilio_api_key_secret}'.encode()).decode()
    path = 'VerificationCheck' if code else 'Verifications'
    fields = {'VerificationSid': sid, 'Code': code} if code else {'To': phone, 'Channel': 'sms'}
    return post_body(f'https://verify.twilio.com/v2/Services/{cfg.twilio_verify_service_sid}/{path}',
                     {'Authorization': 'Basic ' + auth}, urlencode(fields).encode(), 'application/x-www-form-urlencoded')


async def verify(db, actor, phone, code):
    uid = actor.user_id
    now = datetime.now(timezone.utc)
    digest = fingerprint('sms', phone)
    email = phone is None
    if not email and not (digest and cfg.twilio_api_key_secret and cfg.twilio_api_key_sid
                          and re.fullmatch(r'VA[\da-fA-F]{32}', cfg.twilio_verify_service_sid)):
        raise HTTPException(503, 'Phone verification unavailable')
    key = f'{uid}:email' if email else f'{uid}:challenge'
    async with db.begin():
        subject = await identity(db, actor)
        await lock(db, uid, 'contact')
        row = await record(db, key)
        active = row and row.expires_at and row.expires_at > now
        if email and (actor.verified_email or active):
            return {'status': 'verified' if actor.verified_email else 'pending'}
        if email and not (cfg.auth0_verification_token and cfg.oidc_issuer.startswith('https://')):
            raise HTTPException(503, 'Email verification unavailable')
        if code:
            if not active or row.request_hash != digest or row.status != 'pending':
                raise HTTPException(409, 'Request a new code')
            data = row.response_snapshot
            if data['attempts'] >= 5:
                raise HTTPException(429, 'Attempt limit reached')
            row.response_snapshot = {**data, 'attempts': data['attempts'] + 1}
            sid = data['sid']
        else:
            if active:
                raise HTTPException(429, 'Please wait before requesting another code')
            if not row:
                row = IdempotencyRecord(scope=SCOPE, idempotency_key=key)
                db.add(row)
            row.status = 'starting'
            row.request_hash = digest or '0'*64
            row.expires_at = now + timedelta(minutes=60 if email else 2)
            sid = None
    try:
        if email:
            await asyncio.to_thread(post_json, cfg.oidc_issuer.rstrip('/') + '/api/v2/jobs/verification-email',
                                    {'Authorization': 'Bearer ' + cfg.auth0_verification_token}, {'user_id': subject})
            return {'status': 'pending'}
        result = await asyncio.to_thread(verify_request, phone, code, sid)
    except Exception:
        raise HTTPException(502, 'Verification failed. Check the code or try again later.') from None
    if result.get('to') != phone or result.get('service_sid') != cfg.twilio_verify_service_sid:
        raise HTTPException(409, 'Verification mismatch')
    try:
        async with db.begin():
            await lock(db, uid, 'contact')
            await db.refresh(row)
            if row.request_hash != digest or row.expires_at <= datetime.now(timezone.utc):
                raise HTTPException(409, 'Expired code')
            if not code:
                if result.get('status') != 'pending' or not result.get('sid'):
                    raise HTTPException(502, 'Unable to send code')
                row.response_snapshot = {'sid': result['sid'], 'attempts': 0}
                row.status = 'pending'
                row.expires_at = now + timedelta(minutes=10)
                return {'status': 'pending'}
            if (row.status != 'pending' or row.response_snapshot['sid'] != sid or
                    result.get('sid') != sid or result.get('status') != 'approved'):
                raise HTTPException(409, 'Invalid code')
            user = await db.get(User, uid, with_for_update=True)
            if user.phone_number != phone:
                for channel in ('sms', 'whatsapp'):
                    await lock(db, uid, channel)
                    consent = await row_for(db, uid, channel)
                    if consent:
                        consent.status = 'revoked'
                        consent.response_snapshot = {}
                    await revoke_session(db, uid, channel)
                user.phone_number = phone
            proof = await record(db, str(uid))
            if not proof:
                proof = IdempotencyRecord(scope=SCOPE, idempotency_key=str(uid))
                db.add(proof)
            proof.request_hash, proof.status = digest, 'verified'
            row.status, row.response_snapshot = 'used', {}
    except IntegrityError:
        raise HTTPException(409, 'Phone unavailable') from None
    return {'status': 'verified'}
