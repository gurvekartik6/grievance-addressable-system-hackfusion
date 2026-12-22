"""Free-form sandbox messages require a recent, provider-confirmed inbound message."""
import asyncio
import json
import re
from base64 import b64encode
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, build_opener

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from backend.app.core.config import settings
from backend.app.models.registry import IdempotencyRecord
from backend.app.services.channel_consent import fingerprint, normalized

SENDER = '+14155238886'
SCOPE = 'whatsapp:twilio:window'
EXTRA_EVENTS = {'execution.started', 'execution.order_updated', 'jurisdiction.transferred'}
UPDATES = {
    'execution.started': 'Work started.',
    'execution.order_updated': 'Work progress updated.',
    'execution.officer_designated': 'Officer assigned.',
    'execution.officer_reassigned': 'Officer reassigned.',
    'execution.assignment_acknowledged': 'Assignment accepted.',
    'execution.sla_alert': 'Resolution deadline alert.',
    'lifecycle.resolution_proposed': 'Resolution proposed for review.',
    'lifecycle.resolved': 'Resolution available. Please review it in the portal.',
    'lifecycle.reopened': 'Complaint reopened.',
    'lifecycle.clarification_requested': 'Please provide clarification in the portal.',
    'jurisdiction.transferred': 'Department changed.',
}


def active():
    return settings.twilio_whatsapp_from == SENDER


def message(event, language, reference, *, details=None, citizen=True, staff_role=None):
    from backend.app.services.email_agent import compose
    from backend.app.services.phone_agents import sms_agent
    from backend.app.services.email_agent import EVENT_MESSAGES
    fields = dict(details or {})
    if reference and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', reference):
        fields['Tracking ID'] = reference
    # Only trusted structured metadata; never raw complaint text or identity.
    fields = {k: re.sub(r'[\r\n\t*_`~]', ' ', str(v))[:100]
              for k, v in fields.items()
              if k in ('Tracking ID','Department','Category','Status','Priority','SLA deadline (UTC)') and v is not None}
    result = compose(event, language, citizen=citizen, details=fields, staff_role=staff_role)
    body = result['text']
    if event in EXTRA_EVENTS:
        generic = sms_agent(event, language)
        body = body.replace(body.split('\n', 1)[0], UPDATES[event] if language == 'en' else generic, 1)
    heading = result['subject'].split(' — ', 1)[-1] if event in EVENT_MESSAGES else (UPDATES.get(event) if language == 'en' else sms_agent(event, language))
    return '*JanSahayak AI*\n*' + heading + '*\n\n' + body


def lookup(sid):
    from backend.app.services.live_communication import NoRedirect
    auth = b64encode((settings.twilio_api_key_sid + ':' + settings.twilio_api_key_secret).encode()).decode()
    url = f'https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages/{sid}.json'
    with build_opener(NoRedirect()).open(Request(url, headers={'Authorization':'Basic '+auth}), timeout=6) as response:
        return json.loads(response.read(65536))


async def confirm_inbound(db, fields):
    sid = fields.get('MessageSid','')
    phone = normalized('whatsapp', fields.get('From','').removeprefix('whatsapp:'))
    if not re.fullmatch(r'(SM|MM)[a-fA-F0-9]{32}',sid) or not phone or fields.get('From') != 'whatsapp:'+phone:
        raise HTTPException(403,'Invalid sender')
    try:
        source = await asyncio.to_thread(lookup, sid)
        created = parsedate_to_datetime(source['date_created'])
    except Exception:
        raise HTTPException(503,'Inbound verification unavailable') from None
    if (source.get('direction') != 'inbound' or source.get('sid') != sid
            or source.get('account_sid') != settings.twilio_account_sid
            or source.get('to') != 'whatsapp:'+SENDER or source.get('from') != fields['From']
            or source.get('body') != fields.get('Body') or not created.tzinfo
            or created > datetime.now(timezone.utc)+timedelta(seconds=30)):
        raise HTTPException(403,'Unconfirmed message')
    key = fingerprint('whatsapp',phone)
    if not key:
        raise HTTPException(503,'Contact binding unavailable')
    expires = created + timedelta(hours=24)
    stmt = insert(IdempotencyRecord).values(scope=SCOPE,idempotency_key=key,request_hash=key,
        status='verified',expires_at=expires,response_snapshot={})
    await db.execute(stmt.on_conflict_do_update(index_elements=['scope','idempotency_key'],
        set_={'expires_at':expires}, where=IdempotencyRecord.expires_at < expires))


async def window_open(db, phone):
    key = fingerprint('whatsapp',phone)
    if not key:
        return False
    expires = await db.scalar(select(IdempotencyRecord.expires_at).where(
        IdempotencyRecord.scope==SCOPE, IdempotencyRecord.idempotency_key==key,
        IdempotencyRecord.status=='verified'))
    return bool(expires and expires > datetime.now(timezone.utc)+timedelta(minutes=1))
