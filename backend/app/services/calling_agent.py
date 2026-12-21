"""Opt-in Exotel AgentStream intake. No audio recordings or caller-ID-only login."""
import asyncio
import base64
import hmac
import io
import re
import secrets
import struct
import wave
import unicodedata
from backend.app.agents.tracing import trace_step
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, WebSocketDisconnect
from sqlalchemy import select

from backend.app.core.config import settings as cfg
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.models.registry import IdempotencyRecord, User
from backend.app.schemas.citizen import DraftCreate, DraftFields, Confirm
from backend.app.services.citizen_service import CitizenService
from backend.app.services.contact_identity import bound, identity, record, SCOPE
from backend.app.services.channel_consent import lock, fingerprint
from backend.app.services.live_communication import NoRedirect
from backend.app.agents.assistance import protected_description

QUESTIONS = {
    'en': ['Say your one-time call code.', 'What happened?', 'Where? Include a landmark.',
           'Since when?', 'How many people are affected?', 'Is anyone in immediate danger?',
           'Say confirm to submit, or hang up to keep a draft.', 'confirm', 'Tracking number'],
    'hi': ['कॉल कोड बोलें।','समस्या बताएं।','स्थान और पहचान बताएं।','कब से?','कितने लोग प्रभावित हैं?',
           'क्या तुरंत खतरा है?','दर्ज करने के लिए पुष्टि बोलें।','पुष्टि','शिकायत क्रमांक'],
    'mr': ['कॉल कोड सांगा.','समस्या सांगा.','ठिकाण आणि खूण सांगा.','कधीपासून?','किती लोक प्रभावित आहेत?',
           'तातडीचा धोका आहे का?','नोंदणीसाठी पुष्टी म्हणा.','पुष्टी','तक्रार क्रमांक'],
    'gu': ['કૉલ કોડ કહો.','સમસ્યા જણાવો.','સ્થળ અને નિશાની જણાવો.','ક્યારથી?','કેટલા લોકો અસરગ્રસ્ત છે?',
           'તાત્કાલિક જોખમ છે?','નોંધણી માટે પુષ્ટિ કહો.','પુષ્ટિ','ફરિયાદ નંબર'],
    'te': ['కాల్ కోడ్ చెప్పండి.','సమస్య ఏమిటి?','స్థలం గుర్తు చెప్పండి.','ఎప్పటి నుంచి?','ఎంత మందికి ఇబ్బంది?',
           'తక్షణ ప్రమాదం ఉందా?','నమోదుకు నిర్ధారించు అనండి.','నిర్ధారించు','ఫిర్యాదు సంఖ్య']
}


RECOVER={
    'en':'Your draft is saved. Sign in and open saved complaints to continue.',
    'hi':'मसौदा सहेजा गया। आगे बढ़ने के लिए साइन इन करके सहेजी गई शिकायतें खोलें।',
    'mr':'मसुदा जतन केला आहे. पुढे जाण्यासाठी साइन इन करून जतन केलेल्या तक्रारी उघडा.',
    'gu':'ડ્રાફ્ટ સાચવ્યો છે. આગળ વધવા સાઇન ઇન કરીને સાચવેલી ફરિયાદો ખોલો.',
    'te':'ముసాయిదా సేవ్ అయింది. కొనసాగించడానికి సైన్ ఇన్ చేసి సేవ్ చేసిన ఫిర్యాదులు తెరవండి.'
}


def ready():
    return bool(cfg.exotel_account_sid and cfg.google_speech_api_key and len(cfg.exotel_stream_secret)>=32
                and len(cfg.communication_binding_secret)>=32 and not cfg.isolated_demo_mode)


async def authorize(db, actor, language=None):
    if not ready() or not actor.allows('citizen:self'):
        raise HTTPException(409, 'Calling unavailable')
    async with db.begin():
        await identity(db,actor)
        uid=actor.user_id
        await lock(db,uid,'call')
        user=await db.get(User,uid)
        if not await bound(db,uid,user.phone_number):
            raise HTTPException(409,'Verify your phone first')
        profile=await CitizenService(db,uid).profile()
        if profile is None:
            raise HTTPException(409,'Complete citizen profile first')
        lang=language or profile.preferred_language
        if lang not in QUESTIONS:
            raise HTTPException(422,'Unsupported language')
        key='call:'+str(uid)
        now=datetime.now(timezone.utc)
        grant=await record(db,key)
        if grant and grant.expires_at>now:
            raise HTTPException(429,'Call code already issued')
        if not grant:
            grant=IdempotencyRecord(scope=SCOPE,idempotency_key=key)
            db.add(grant)
        code=str(secrets.randbelow(900000)+100000)
        grant.request_hash=fingerprint('call',user.phone_number+':'+code)
        grant.expires_at=now+timedelta(minutes=5)
        grant.status='pending'
        grant.response_snapshot={'language':lang}
        return {'code':code}


def speech(text, lang, audio=None):
    import json
    from urllib.request import Request, build_opener
    if audio is None:
        url='https://texttospeech.googleapis.com/v1/text:synthesize'
        payload={'input':{'text':text},'voice':{'languageCode':lang+'-IN'},
                 'audioConfig':{'audioEncoding':'LINEAR16','sampleRateHertz':8000}}
    else:
        url='https://speech.googleapis.com/v1/speech:recognize'
        payload={'config':{'encoding':'LINEAR16','sampleRateHertz':8000,'languageCode':lang+'-IN'},
                 'audio':{'content':base64.b64encode(audio).decode()}}
    req=Request(url,data=json.dumps(payload).encode(),headers={'X-Goog-Api-Key':cfg.google_speech_api_key,
                                                              'Content-Type':'application/json'})
    with build_opener(NoRedirect()).open(req,timeout=12) as response:
        result=json.loads(response.read(2000000))
    if audio is not None:
        return ' '.join(v['alternatives'][0]['transcript'] for v in result.get('results',[])).strip()[:600]
    with wave.open(io.BytesIO(base64.b64decode(result['audioContent']))) as wav:
        if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(8000,1,2):
            raise ValueError('Unsupported audio format')
        return wav.readframes(wav.getnframes())


async def receive(ws, frames):
    while True:
        msg=await ws.receive_json()
        if msg['event']=='mark' and msg.get('mark',{}).get('name')==ws.state.playback_id:
            ws.state.played.set()
        if msg['event']=='stop':
            raise WebSocketDisconnect()
        if msg['event']=='media':
            if msg.get('stream_sid')!=ws.state.stream_id:
                raise ValueError('Stream mismatch')
            frame=base64.b64decode(msg['media']['payload'],validate=True)
            if len(frame)!=320:
                raise ValueError('Unexpected audio frame')
            if frames.full():
                frames.get_nowait()
            frames.put_nowait(frame)


async def conversation(ws, start, frames):
    phone=start['from']
    if re.fullmatch(r'0?[6-9][0-9]{9}',phone):
        phone='+91'+phone[-10:]
    if not re.fullmatch(r'\+[1-9][0-9]{7,14}',phone):
        return
    async with AsyncSessionFactory() as db, db.begin():
        users=(await db.scalars(select(User).where(User.phone_number==phone,User.is_active.is_(True),
                                               User.is_service_account.is_(False)).limit(2))).all()
        if len(users)!=1:return
        user=users[0]
        if not user or not await bound(db,user.id,phone):
            return
        uid=user.id
        await lock(db,uid,'call')
        grant=await record(db,'call:'+str(uid))
        if not grant or grant.status!='pending' or grant.expires_at<=datetime.now(timezone.utc):
            return
        lang=(grant.response_snapshot or {}).get('language','en')
        deadline=grant.expires_at
        expected=grant.request_hash
        grant.status='used'
    q=QUESTIONS[lang]

    async def say(text):
        pcm=await asyncio.to_thread(speech,text,lang)
        for offset in range(0,len(pcm),1600):
            await ws.send_json({'event':'media','stream_sid':start['stream_sid'],
                                'media':{'payload':base64.b64encode(pcm[offset:offset+1600].ljust(1600,b'\0')).decode()}})
            await asyncio.sleep(.1)
        # Wait for the actual playback boundary before capturing speech.
        ws.state.playback_id=secrets.token_hex(8)
        ws.state.played.clear()
        await ws.send_json({'event':'mark','stream_sid':start['stream_sid'],
                            'mark':{'name':ws.state.playback_id}})
        await asyncio.wait_for(ws.state.played.wait(),5)

    async def ask(text):
        await say(text)
        while not frames.empty():
            frames.get_nowait()
        buf=bytearray()
        quiet=0
        for _ in range(750):
            frame=await asyncio.wait_for(frames.get(),3)
            loud=max(map(abs,struct.unpack('<160h',frame)))>800
            if loud or buf:
                buf.extend(frame)
                quiet=0 if loud else quiet+1
            if quiet>=60:
                break
        if not buf:
            return ''
        return await asyncio.to_thread(speech,'',lang,bytes(buf))

    spoken=await ask(q[0])
    pin=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c
                for c in spoken if not c.isspace() and c not in '-.,।')
    if datetime.now(timezone.utc)>=deadline or not re.fullmatch('[0-9]{6}',pin) or not hmac.compare_digest(expected,fingerprint('call',phone+':'+pin)):
        return
    answers=[]
    draft=None
    from backend.app.api.v1.endpoints.assistance import Intake, intake_advisory
    from backend.app.schemas.citizen import DraftUpdate
    for i in range(1,6):
        answer=await ask(q[i])
        if not answer or (i==2 and len(answer)>100):
            answer=await ask(q[i])
        if not answer or (i==2 and len(answer)>100):
            return
        answers.append(answer)
        # Keep the routing input free of question keywords such as danger.
        description='\n'.join([answers[0]]+[f'{q[j+1]} {a}' for j,a in enumerate(answers) if j])
        if len(description.encode('utf-8'))>4300:
            await say(RECOVER[lang])
            return
        if any(protected_description(a) for a in answers):
            return
        place=answers[1] if i>=2 else None
        async with AsyncSessionFactory() as db, db.begin():
            service=CitizenService(db,uid)
            category=None
            if i==5:
                with trace_step('intake_advisory'):
                    result=await intake_advisory(Intake(description=answers[0],locality_reference=place),db,uid)
                category=next(iter(result.get('candidates') or []),None)
            fields=DraftFields(description=description,locality_reference=place,
                               category_candidate=category['id'] if category and not category['protected'] else None)
            if draft is None:
                draft=await service.create_draft(DraftCreate(language=lang,input_mode='voice',draft_fields=fields),
                                                 transaction=False,key='call:'+start['call_sid'])
            else:
                draft=await service.update_draft(UUID(draft['draft_id']),DraftUpdate(
                    expected_draft_version=draft['version'],draft_fields=fields),transaction=False)
    if not fields.category_candidate or protected_description(description):
        await say(RECOVER[lang])
        return
    confirmation=await ask(description+'. '+category['name']+'. '+category['department']+'. '+q[6])
    if confirmation.casefold().strip(' .।!')!=q[7]:
        await say(RECOVER[lang])
        return
    async with AsyncSessionFactory() as db, db.begin():
        user=await db.get(User,uid,with_for_update=True)
        if not user or not user.is_active or user.is_service_account or user.phone_number!=phone or not await bound(db,uid,phone):
            return
        receipt=await CitizenService(db,uid).confirm(UUID(draft['draft_id']),Confirm(
            expected_draft_version=draft['version'],citizen_confirmed=True,confirmed_fields=fields),
            'call:'+start['call_sid'],transaction=False,external=True)
    await say(q[8]+' '+' '.join(receipt['tracking_reference']))


async def stream(ws):
    await ws.accept()
    try:
        async with asyncio.timeout(360):
            msg=await asyncio.wait_for(ws.receive_json(),5)
            if msg['event']=='connected':
                msg=await asyncio.wait_for(ws.receive_json(),5)
            start=msg['start']
            if (not ready() or not start.get('stream_sid') or not start.get('from')
                    or msg.get('stream_sid',start['stream_sid'])!=start['stream_sid']):
                return
            if (msg['event']!='start' or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',start['call_sid']) or start['account_sid']!=cfg.exotel_account_sid
                    or str(start['media_format']['sample_rate'])!='8000'
                    or not hmac.compare_digest(start['custom_parameters'].get('secret',''),cfg.exotel_stream_secret)):
                return
            ws.state.stream_id=start['stream_sid']
            ws.state.playback_id=''
            ws.state.played=asyncio.Event()
            frames=asyncio.Queue(maxsize=100)
            reader=asyncio.create_task(receive(ws,frames))
            try:
                with trace_step('exotel_intake'):
                    task=asyncio.create_task(conversation(ws,start,frames))
                    try:
                        done,_=await asyncio.wait([reader,task],return_when=asyncio.FIRST_COMPLETED)
                        for finished in done:
                            finished.result()
                    finally:
                        task.cancel()
                        await asyncio.gather(task,return_exceptions=True)
            finally:
                reader.cancel()
                await asyncio.gather(reader,return_exceptions=True)
    except (WebSocketDisconnect,TimeoutError):
        pass
    except Exception:
        import logging
        logging.getLogger(__name__).warning('Voice intake interrupted')
    finally:
        try:
            await ws.close()
        except (RuntimeError,WebSocketDisconnect):
            pass
