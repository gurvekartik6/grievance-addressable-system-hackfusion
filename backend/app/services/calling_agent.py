"""Opt-in Exotel AgentStream intake. No audio recordings or caller-ID-only login."""
import asyncio
import logging
from backend.app.services.exotel_start import caller_number, rejection
import base64
import hmac
import httpx
import re
import secrets
import struct
import unicodedata
from backend.app.agents.tracing import trace_step
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, WebSocketDisconnect
from sqlalchemy import select

from backend.app.core.config import settings as cfg
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.models.registry import IdempotencyRecord, User, AuditLog
from backend.app.schemas.citizen import DraftCreate, DraftFields, Confirm
from backend.app.services.citizen_service import CitizenService
from backend.app.services.contact_identity import bound, identity, record, SCOPE
from backend.app.services.channel_consent import lock, fingerprint
from backend.app.services import call_speech
from backend.app.agents.assistance import protected_description

logger=logging.getLogger(__name__)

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
    return bool(cfg.exotel_account_sid and cfg.groq_api_key and cfg.stt_provider=="groq" and cfg.tts_provider=="espeak" and len(cfg.exotel_stream_secret)>=32
                and len(cfg.communication_binding_secret)>=32 and not cfg.isolated_demo_mode)


async def authorize(db, actor, language=None, purpose="register"):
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
        grant.response_snapshot={'language':lang, 'purpose':purpose}
        return {'code':code}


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


async def conversation(ws, start, frames, client):
    phone=caller_number(start.get('from'))
    if not phone:
        return
    async with AsyncSessionFactory() as db, db.begin():
        users=(await db.scalars(select(User).where(User.phone_number==phone,User.is_active.is_(True),
                                               User.is_service_account.is_(False)).limit(2))).all()
        if len(users)!=1:
            logger.warning('exotel stage=caller_unmatched')
            return
        user=users[0]
        if not user or not await bound(db,user.id,phone):
            logger.warning("exotel stage=phone_unverified")
            return
        uid=user.id
        await lock(db,uid,'call')
        grant=await record(db,'call:'+str(uid))
        if not grant or grant.status!='pending' or grant.expires_at<=datetime.now(timezone.utc):
            logger.warning('exotel stage=no_active_code')
            return
        lang=(grant.response_snapshot or {}).get('language','en')
        purpose=(grant.response_snapshot or {}).get('purpose','register')
        deadline=grant.expires_at
        expected=grant.request_hash
        grant.status='used'
        execution=uuid4()
        db.add(call_event(execution,'started'))
    ws.state.execution=execution
    q=QUESTIONS[lang]

    async def say(text):
        with trace_step('call_tts'):
            pcm=await call_speech.speak(text,lang,fixed=text in q or text==RECOVER[lang])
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
        # Never accept a cut-off response (especially a partial confirmation).
        if quiet < 60:
            return ''
        try:
            with trace_step('call_stt'):
                return await call_speech.recognize(client,bytes(buf),lang,cfg.groq_api_key,cfg.groq_stt_model)
        except call_speech.SpeechUnavailable:
            if draft is not None:
                await say(RECOVER[lang])
            raise

    draft=None
    logger.info('exotel stage=prompt_code')
    spoken=await ask(q[0])
    pin=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c
                for c in spoken if not c.isspace() and c not in '-.,।')
    if datetime.now(timezone.utc)>=deadline or not re.fullmatch('[0-9]{6}',pin) or not hmac.compare_digest(expected,fingerprint('call',phone+':'+pin)):
        logger.warning('exotel stage=code_rejected')
        return
    if purpose=='status':
        from backend.app.services.call_status import latest
        async with AsyncSessionFactory() as db, db.begin():
            response=await latest(db,uid,phone,lang)
        if response:
            await say(response)
            ws.state.outcome='status_played'
        return
    if purpose!='register':
        return
    answers=[]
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
        if protected_description(answer):
            return
        place=answers[1] if i>=2 else None
        async with AsyncSessionFactory() as db, db.begin():
            service=CitizenService(db,uid)
            fields=DraftFields(description=description,locality_reference=place)
            if draft is None:
                draft=await service.create_draft(DraftCreate(language=lang,input_mode='voice',draft_fields=fields),
                                                 transaction=False,key='call:'+start['call_sid'])
            else:
                draft=await service.update_draft(UUID(draft['draft_id']),DraftUpdate(
                    expected_draft_version=draft['version'],draft_fields=fields),transaction=False)
    # All five answers have committed before advisory or readback can fail.
    async with AsyncSessionFactory() as db, db.begin():
        with trace_step('intake_advisory'):
            result=await intake_advisory(Intake(description=answers[0],locality_reference=place),db,uid)
        category=next(iter(result.get('candidates') or []),None)
        if category and not category['protected'] and not protected_description(description):
            fields=DraftFields(description=description,locality_reference=place,category_candidate=category['id'])
            draft=await CitizenService(db,uid).update_draft(UUID(draft['draft_id']),DraftUpdate(
                expected_draft_version=draft['version'],draft_fields=fields),transaction=False)
    if not fields.category_candidate:
        await say(RECOVER[lang])
        return
    # Read back in bounded segments, including any longer Indic-language replies.
    for line in description.splitlines():
        if line.strip():
            await say(line)
    confirmation=await ask(category['name']+'. '+category['department']+'. '+q[6])
    if confirmation.casefold().strip(' .।!')!=q[7]:
        await say(RECOVER[lang])
        return
    async with AsyncSessionFactory() as db, db.begin():
        user=await db.get(User,uid,with_for_update=True)
        if not user or not user.is_active or user.is_service_account or user.phone_number!=phone or not await bound(db,uid,phone):
            return
        receipt=await CitizenService(db,uid).confirm(UUID(draft['draft_id']),Confirm(
            expected_draft_version=draft['version'],citizen_confirmed=True,confirmed_fields=fields),
            'call:'+start['call_sid'],transaction=False,external=True,call_answers=answers)
    ws.state.outcome='registered'
    await say(q[8]+' '+' '.join(receipt['tracking_reference']))


def call_event(execution, outcome):
    return AuditLog(actor_type='system', action='voice.'+outcome,
                    subject_type='voice_call', subject_id=execution)


async def stream(ws):
    ws.state.execution=None
    ws.state.outcome='incomplete'
    await ws.accept()
    logger.info('exotel stage=socket_accepted')
    try:
        async with asyncio.timeout(360):
            msg=await asyncio.wait_for(ws.receive_json(),5)
            if msg['event']=='connected':
                msg=await asyncio.wait_for(ws.receive_json(),5)
            reason=rejection(msg,cfg.exotel_account_sid,cfg.exotel_stream_secret)
            if reason or not ready():
                logger.warning('exotel stage=rejected reason=%s',reason or 'not_configured')
                return
            start=msg['start']
            logger.info('exotel stage=authenticated')
            ws.state.stream_id=start['stream_sid']
            ws.state.playback_id=''
            ws.state.played=asyncio.Event()
            frames=asyncio.Queue(maxsize=100)
            reader=asyncio.create_task(receive(ws,frames))
            try:
                async with httpx.AsyncClient(timeout=10,follow_redirects=False,trust_env=False) as client:
                    await run_stream(ws,start,frames,reader,client)
            finally:
                reader.cancel()
                await asyncio.gather(reader,return_exceptions=True)
    except WebSocketDisconnect:
        logger.info('exotel stage=disconnected')
    except TimeoutError:
        logger.warning('exotel stage=timeout')
    except Exception as exc:
        logger.warning('exotel stage=interrupted error_type=%s',type(exc).__name__)
    finally:
        if ws.state.execution:
            try:
                async with asyncio.timeout(3), AsyncSessionFactory() as db, db.begin():
                    db.add(call_event(ws.state.execution,ws.state.outcome))
            except Exception:
                logger.warning('exotel stage=audit_unavailable')
        try:
            await ws.close()
        except (RuntimeError,WebSocketDisconnect):
            pass


async def run_stream(ws,start,frames,reader,client):
    with trace_step('exotel_intake'):
        task=asyncio.create_task(conversation(ws,start,frames,client))
        try:
            done,_=await asyncio.wait([reader,task],return_when=asyncio.FIRST_COMPLETED)
            for finished in done:
                finished.result()
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
