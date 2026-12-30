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


def active():
    return settings.twilio_whatsapp_from == SENDER


EXTRA_MESSAGES = {
    'en': [('Work started','Work on your grievance has started.'), ('Work progress updated','Work progress has been updated.'), ('Department changed','Your grievance has been transferred to the responsible department.')],
    'hi': [('कार्य शुरू हुआ','आपकी शिकायत पर कार्य शुरू हो गया है।'), ('कार्य प्रगति अपडेट','कार्य की प्रगति अपडेट की गई है।'), ('विभाग बदला गया','आपकी शिकायत संबंधित विभाग को भेज दी गई है।')],
    'mr': [('काम सुरू झाले','आपल्या तक्रारीवरील काम सुरू झाले आहे.'), ('कामाची प्रगती','कामाची प्रगती अद्ययावत झाली आहे.'), ('विभाग बदलला','आपली तक्रार संबंधित विभागाकडे पाठवली आहे.')],
    'gu': [('કામ શરૂ થયું','તમારી ફરિયાદ પર કામ શરૂ થયું છે.'), ('કામની પ્રગતિ','કામની પ્રગતિ અપડેટ થઈ છે.'), ('વિભાગ બદલાયો','તમારી ફરિયાદ સંબંધિત વિભાગને મોકલવામાં આવી છે.')],
    'te': [('పని ప్రారంభమైంది','మీ ఫిర్యాదుపై పని ప్రారంభమైంది.'), ('పని పురోగతి','పని పురోగతి నవీకరించబడింది.'), ('విభాగం మారింది','మీ ఫిర్యాదు సంబంధిత విభాగానికి బదిలీ చేయబడింది.')],
}
EXTRA_ORDER = ('execution.started', 'execution.order_updated', 'jurisdiction.transferred')


def message(event, language, reference, *, details=None, citizen=True, staff_role=None):
    from backend.app.services.email_agent import compose, FIELD_LABELS
    language = str(language or 'en').lower().replace('_', '-').split('-')[0]
    if language not in EXTRA_MESSAGES:
        language = 'en'
    fields = dict(details or {})
    if reference and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', reference):
        fields['Tracking ID'] = reference
    fields = {k: re.sub(r'[\r\n\t*_\x60~]', ' ', str(v))[:100]
              for k, v in fields.items()
              if k in ('Tracking ID','Department','Category','Status','Priority','SLA deadline (UTC)') and v is not None}
    result = compose(event, language, citizen=citizen, details=fields, staff_role=staff_role)
    body = result['text']
    heading = result['subject'].split(' — ', 1)[-1]
    if event in EXTRA_EVENTS:
        heading, description = EXTRA_MESSAGES[language][EXTRA_ORDER.index(event)]
        body = description + '\n' + body.split('\n', 1)[1]
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('https://grievance-addressable-system-hackfu.vercel.app/'):
            lines[i] = FIELD_LABELS[language][6] + ':\n' + line
    return '*JanSahayak AI*\n*' + heading + '*\n\n' + '\n'.join(lines)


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
