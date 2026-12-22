"""Durable, explicitly authenticated external intake. No LLM receives raw messages.
A short-lived portal-issued capability is required on every external command.
Messages are data, never executable instructions; only existing citizen services mutate cases.
"""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import hmac
from difflib import SequenceMatcher
import unicodedata
import re
import secrets
from uuid import UUID,uuid5,NAMESPACE_URL
from fastapi import HTTPException
from sqlalchemy import select,func,text
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.config import settings
from backend.app.core.auth import Principal
from backend.app.models.registry import (IdempotencyRecord,User,UserRole,RolePermission,Permission,
    GrievanceCategory,Department,Notification,OutboxEvent,AIActionLog,AgentRun,AgentToolCall)
from backend.app.schemas.citizen import DraftCreate,DraftFields,DraftUpdate,Confirm
from backend.app.services.citizen_service import CitizenService
from backend.app.services import channel_consent as consent

SCOPE='communication:external_session'
CHANNELS=('email','sms','whatsapp')
PROMPTS={
 'draft_evidence_saved':('Evidence saved for this draft. Review the draft and confirm submission before sharing.','मसौदे के लिए प्रमाण सहेजा गया। भेजने से पहले समीक्षा और पुष्टि करें।','मसुद्यासाठी पुरावा जतन झाला. पाठवण्यापूर्वी तपासा आणि पुष्टी करा.','ડ્રાફ્ટ માટે પુરાવો સાચવાયો. મોકલતા પહેલાં સમીક્ષા અને પુષ્ટિ કરો.','డ్రాఫ్ట్ కోసం ఆధారం సేవ్ అయింది. పంపే ముందు సమీక్షించి నిర్ధారించండి.'),
 'evidence_ready':('Send one public-site photo or location to share with the department.','विभाग से साझा करने के लिए एक सार्वजनिक स्थल का फोटो या स्थान भेजें।','विभागाशी शेअर करण्यासाठी सार्वजनिक ठिकाणाचा फोटो किंवा स्थान पाठवा.','વિભાગ સાથે શેર કરવા જાહેર સ્થળનો ફોટો અથવા સ્થાન મોકલો.','విభాగంతో పంచుకోవడానికి ప్రజా స్థల ఫోటో లేదా స్థానాన్ని పంపండి.'),
 'evidence_saved':('Evidence saved.','प्रमाण सहेजा गया।','पुरावा जतन झाला.','પુરાવો સાચવાયો.','ఆధారం సేవ్ అయింది.'),
 'start':('Describe the issue with DESC followed by your description.','DESC के बाद समस्या लिखें।','DESC नंतर समस्या लिहा.','DESC પછી સમસ્યા લખો.','DESC తరువాత సమస్యను రాయండి.'),
 'location':('Send LOC followed by the locality or ward.','LOC के बाद स्थान लिखें।','LOC नंतर ठिकाण लिहा.','LOC પછી વિસ્તાર લખો.','LOC తరువాత ప్రాంతం రాయండి.'),
 'category':('Send CAT followed by the exact category name or code from the portal.','CAT के बाद पोर्टल की श्रेणी का नाम या कोड लिखें।','CAT नंतर पोर्टलवरील श्रेणीचे नाव किंवा कोड लिहा.','CAT પછી પોર્ટલની શ્રેણીનું નામ અથવા કોડ લખો.','CAT తరువాత పోర్టల్‌లోని వర్గం పేరు లేదా కోడ్ రాయండి.'),
 'review':('Review your saved draft in the portal. Confirm there or, on WhatsApp, reply CONFIRM after reviewing. Other channels require CONFIRM and the draft version.','पोर्टल पर ड्राफ्ट देखें। वहीं पुष्टि करें या CONFIRM और ड्राफ्ट संस्करण भेजें।','पोर्टलवर मसुदा तपासा. तिथे पुष्टी करा किंवा CONFIRM व आवृत्ती पाठवा.','પોર્ટલમાં ડ્રાફ્ટ તપાસો. ત્યાં પુષ્ટિ કરો અથવા CONFIRM અને આવૃત્તિ મોકલો.','పోర్టల్‌లో డ్రాఫ్ట్ చూడండి. అక్కడ నిర్ధారించండి లేదా CONFIRM మరియు వెర్షన్ పంపండి.'),
 'submitted':('Complaint submitted. Sign in to view the receipt and tracking reference.','शिकायत दर्ज हुई। रसीद और ट्रैकिंग के लिए साइन इन करें।','तक्रार नोंदवली. पावती व क्रमांकासाठी साइन इन करा.','ફરિયાદ નોંધાઈ. રસીદ અને ટ્રેકિંગ માટે સાઇન ઇન કરો.','ఫిర్యాదు నమోదైంది. రసీదు, ట్రాకింగ్ కోసం సైన్ ఇన్ చేయండి.'),
 'portal':('Continue securely in the portal. No external case details are sent.','सुरक्षित पोर्टल में जारी रखें।','सुरक्षित पोर्टलवर पुढे जा.','સુરક્ષિત પોર્ટલમાં આગળ વધો.','సురక్షిత పోర్టల్‌లో కొనసాగించండి.'),
 'category_retry':('Category not found. Choose an exact name or code from the portal.','श्रेणी नहीं मिली। पोर्टल से सही नाम या कोड चुनें।','श्रेणी सापडली नाही. पोर्टलवरील नाव किंवा कोड निवडा.','શ્રેણી મળી નથી. પોર્ટલ પરથી નામ અથવા કોડ પસંદ કરો.','వర్గం కనబడలేదు. పోర్టల్ నుండి పేరు లేదా కోడ్ ఎంచుకోండి.'),
 'invalid':('Command not accepted. Check the portal for the current draft and instructions.','कमांड स्वीकार नहीं हुआ। पोर्टल पर निर्देश देखें।','आदेश स्वीकारला नाही. पोर्टलवरील सूचना पहा.','આદેશ સ્વીકારાયો નથી. પોર્ટલની સૂચનાઓ જુઓ.','కమాండ్ అంగీకరించబడలేదు. పోర్టల్ సూచనలు చూడండి.'),
 'clarified':('Clarification saved. Sign in to review progress.','स्पष्टीकरण सहेजा गया।','स्पष्टीकरण जतन झाले.','સ્પષ્ટતા સાચવાઈ.','వివరణ సేవ్ అయింది.'),
}
def prompt(code,lang,suggestions=None):
    base=PROMPTS[code][{'en':0,'hi':1,'mr':2,'gu':3,'te':4}.get(lang,0)]
    if code=='category_retry' and suggestions:
        base+='\n'+'\n'.join(suggestions[:3])
    return base

def natural_command(value,stage):
    match=re.fullmatch(r'(DESC|LOC|CAT|CONFIRM|START|EVIDENCE)(?:\s+([\s\S]*))?',value.strip(),re.IGNORECASE)
    if match:return match.group(1).upper(),(match.group(2) or '').strip()
    return {'start':'DESC','location':'LOC','category':'CAT'}.get(stage,'START'),value if stage!='review' else ''

def detect_language(value,fallback='en'):
    counts={'gu':0,'te':0,'dev':0,'en':0}
    for ch in value:
        n=ord(ch)
        if 0x0A80<=n<=0x0AFF:counts['gu']+=1
        elif 0x0C00<=n<=0x0C7F:counts['te']+=1
        elif 0x0900<=n<=0x097F:counts['dev']+=1
        elif ch.isascii() and ch.isalpha():counts['en']+=1
    script=max(counts,key=counts.get)
    if counts[script]<3:return fallback
    if script=='dev':
        words=set(re.findall(r'[\u0900-\u097f]+',value))
        mr=len(words & {'आहे','आहेत','पासून','येथे','करावी','झाले','नाही','आमच्या','पाणी'})
        hi=len(words & {'है','हैं','से','यहाँ','करें','नहीं','हमारे','पानी'})
        return 'mr' if mr>hi else 'hi' if hi>mr else fallback if fallback in ('hi','mr') else 'hi'
    return script

def category_key(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

def rank_categories(value,rows):
    key=category_key(value)
    ranked=sorted(((SequenceMatcher(None,key,category_key(c.name)).ratio(),c) for c in rows),
        key=lambda item:(-item[0],item[1].code))
    return [c for score,c in ranked[:3] if score>=0.45]

def digest(token):return sha256(token.encode()).hexdigest()
def parse(body):
    if not isinstance(body,str) or len(body)>6000:return None
    m=re.fullmatch(r'JS ([A-Za-z0-9_-]{32,64})\s+(START|DESC|LOC|CAT|CONFIRM|STATUS|CLARIFY|RESET|EVIDENCE)(?:[ \t]+([\s\S]*))?',body.strip())
    if not m:return None
    return m.group(1),m.group(2),(m.group(3) or '').strip()

def available(channel):
    if not (settings.live_channels and settings.external_intake_enabled and channel in CHANNELS):return False
    from backend.app.services.live_communication import configured_channels
    if not configured_channels()[channel]:return False
    if channel=='email':
        return bool(settings.resend_webhook_secret and settings.resend_api_key and consent.normalized('email',settings.resend_receiving_address))
    return consent.verification_ready(channel)

async def citizen_actor(db,uid):
    user=await db.get(User,uid)
    if not user or not user.is_active or user.is_service_account:return None,None
    grants=(await db.execute(select(Permission.code,UserRole.scope_department_id)
        .select_from(UserRole).join(RolePermission,RolePermission.role_id==UserRole.role_id)
        .join(Permission,Permission.id==RolePermission.permission_id).where(UserRole.user_id==uid))).all()
    actor=Principal(frozenset(tuple(x) for x in grants),uid)
    return (actor,user) if actor.allows('citizen:self') else (None,None)

async def session_lock(db,uid,channel):
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:scope),hashtext(:key))'),
        {'scope':SCOPE,'key':f'{uid}:{channel}'})

async def get_session(db,uid,channel):
    return await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,
        IdempotencyRecord.idempotency_key==f'{uid}:{channel}').execution_options(populate_existing=True))

async def session_target(db,uid,channel):
    if channel in ('email','sms','whatsapp'):
        return await consent.outbound_target(db,uid,channel)
    return consent.approved_target(uid,channel)

async def sender_owner(db,channel,sender):
    target=consent.normalized(channel,sender)
    if not target:return None
    if channel not in ('email','sms','whatsapp') or settings.isolated_demo_mode:
        return consent.unique_owner(channel,target)
    predicate=func.lower(User.email)==target.lower() if channel=='email' else User.phone_number==target
    rows=(await db.scalars(select(User.id).where(predicate).limit(2))).all()
    if len(rows)!=1:return None
    uid=rows[0]
    return uid if await consent.outbound_target(db,uid,channel)==target else None

async def issue(db,actor,channel):
    if not actor.user_id or not actor.allows('citizen:self') or not available(channel):
        raise HTTPException(403,'External intake unavailable')
    uid=actor.user_id
    async with db.begin():
        if not await consent.allowed(db,uid,channel,claim=True):raise HTTPException(403,'Verify channel first')
        await session_lock(db,uid,channel)
        row=await get_session(db,uid,channel)
        token=secrets.token_urlsafe(32)
        expires=datetime.now(timezone.utc)+timedelta(hours=1)
        snapshot={'draft_id':(row.response_snapshot or {}).get('draft_id') if row else None,
            'binding':consent.fingerprint(channel,await session_target(db,uid,channel))}
        if row:
            row.request_hash=digest(token);row.status='active';row.expires_at=expires;row.response_snapshot=snapshot
        else:
            db.add(IdempotencyRecord(scope=SCOPE,idempotency_key=f'{uid}:{channel}',resource_type='user',
                resource_id=uid,request_hash=digest(token),status='active',expires_at=expires,response_snapshot=snapshot))
        return {'channel':channel,'prefix':'JS '+token,'expires_at':expires,
            'destination':settings.resend_receiving_address if channel=='email' else consent.service_number(channel)}

async def status(db,actor):
    if not actor.user_id or not actor.allows('citizen:self'):raise HTTPException(403,'Citizen permission required')
    rows=[]
    for channel in CHANNELS:
        row=await get_session(db,actor.user_id,channel)
        view=None
        if row and (row.response_snapshot or {}).get('draft_id'):
            try:view=await CitizenService(db,actor.user_id).recover_draft(UUID(row.response_snapshot['draft_id']))
            except (ValueError,HTTPException):pass
        if view and view.get('draft_fields',{}).get('category_candidate'):
            category=await db.get(GrievanceCategory,UUID(view['draft_fields']['category_candidate']))
            view['category_name']=category.name if category else None
        rows.append({'channel':channel,'available':available(channel) and await consent.allowed(db,actor.user_id,channel),
            'draft':view,'expires_at':row.expires_at if row else None})
    return rows

async def queue_reply(db,uid,channel,code,lang,event_key,session_hash,suggestions=None):
    # Fixed prompts only. No raw message, token, tracking reference or complaint content.
    from backend.app.services.live_communication import EVENT
    nid=uuid5(NAMESPACE_URL,f'jansahayak:external-reply:{channel}:{event_key}')
    created=await db.scalar(insert(Notification).values(id=nid,recipient_user_id=uid,channel=channel,
        template_key='communication.intake_reply',status='pending',payload={'simulated':False,'external_reply':True,
            'prompt':code,'suggestions':suggestions or [],'language':lang,'event_id':str(event_key),'session_hash':session_hash,'expires_at':(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()})
        .on_conflict_do_nothing(index_elements=['id']).returning(Notification.id))
    if created:db.add(OutboxEvent(aggregate_type='notification',aggregate_id=nid,event_type=EVENT,payload={'notification_id':str(nid)}))

async def reply_allowed(db,n):
    from backend.app.services.live_communication import destination
    p=n.payload or {}
    uid=n.recipient_user_id
    if not uid or n.citizen_id or n.template_key!='communication.intake_reply' or p.get('prompt') not in PROMPTS or not available(n.channel):return None
    try:
        if datetime.fromisoformat(p['expires_at'])<=datetime.now(timezone.utc):return None
    except (ValueError,TypeError,KeyError):return None
    actor,_=await citizen_actor(db,uid)
    if not actor or not await consent.allowed(db,uid,n.channel,claim=True):return None
    current=await get_session(db,uid,n.channel)
    if not current or current.status!='active' or not current.expires_at or current.expires_at<=datetime.now(timezone.utc):return None
    if current.request_hash!=p.get('session_hash') or (current.response_snapshot or {}).get('binding')!=consent.fingerprint(n.channel,await session_target(db,uid,n.channel)):return None
    return await consent.outbound_target(db,uid,n.channel) if n.channel in ('email','sms','whatsapp') else destination(uid,n.channel)

async def pick_category(db,value):
    rows=(await db.scalars(select(GrievanceCategory).join(Department,Department.id==GrievanceCategory.responsible_department_id)
        .where(Department.is_active.is_(True),func.lower(GrievanceCategory.code)==value.lower()).limit(2))).all()
    if not rows:
        rows=(await db.scalars(select(GrievanceCategory).join(Department,Department.id==GrievanceCategory.responsible_department_id)
            .where(Department.is_active.is_(True),func.lower(GrievanceCategory.name)==value.lower()).limit(2))).all()
    if len(rows)==1:return rows[0]
    return None

async def category_suggestions(db,value):
    rows=(await db.scalars(select(GrievanceCategory).join(Department,Department.id==GrievanceCategory.responsible_department_id)
        .where(Department.is_active.is_(True),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False))
        .order_by(GrievanceCategory.code).limit(1000))).all()
    ranked=rank_categories(value,rows)
    if rows and settings.local_embedding_model_path:
        import asyncio
        from backend.app.agents.incident_matching import semantic_scores
        from backend.app.services.live_communication import protected_description
        if not protected_description(value):
            try:
                scores=await asyncio.wait_for(asyncio.to_thread(semantic_scores,settings.local_embedding_model_path,value,[c.name for c in rows]),timeout=5)
                if len(scores)==len(rows):
                    semantic=[rows[i] for i in sorted(range(len(rows)),key=lambda i:-scores[i])[:3] if scores[i]>=0.55]
                    ranked=list(dict.fromkeys([c.code for c in ranked+semantic]))
                    by_code={c.code:c for c in rows}
                    ranked=[by_code[k] for k in ranked[:3]]
            except Exception:
                pass
    return [f'CAT {c.code} — {c.name}'[:200] for c in ranked]

def next_prompt(view):
    fields=view.get('draft_fields',{})
    if not fields.get('description'):return 'start'
    if not fields.get('locality_reference'):return 'location'
    if not fields.get('category_candidate'):return 'category'
    return 'review'

async def step(db,actor,user,row,command,value,event_key):
    service=CitizenService(db,actor.user_id)
    data=dict(row.response_snapshot or {})
    draft_id=UUID(data['draft_id']) if data.get('draft_id') else None
    if command=='EVIDENCE':
        if value.upper()=='DRAFT':
            if not draft_id:raise HTTPException(422,'Start a draft first')
            draft=await service.owned_draft(draft_id,True)
            if draft.draft_status=='submitted':raise HTTPException(409,'Draft submitted')
            data.pop('evidence_gid',None)
            row.response_snapshot={**data,'evidence_draft':str(draft_id)}
            return 'evidence_ready'
        if not value or len(value)>100:raise HTTPException(422,'Reference required')
        result=await service.grievances(reference=value)
        from backend.app.services.civic_access import evidence_case
        gid=UUID(result['grievance_id'])
        await evidence_case(db,gid,actor,True)
        data.pop('evidence_draft',None)
        row.response_snapshot={**data,'evidence_gid':str(gid)}
        return 'evidence_ready'
    if command=='RESET':
        row.response_snapshot={'binding':data.get('binding'),'whatsapp_authenticated':data.get('whatsapp_authenticated',False),'draft_id':None};return 'start'
    if command=='START':
        if draft_id:
            draft=await service.owned_draft(draft_id)
            if draft.draft_status=='submitted':return 'submitted'
            if draft.expires_at and draft.expires_at<=datetime.now(timezone.utc):return 'portal'
            view=await service.recover_draft(draft_id)
            return next_prompt(view)
        profile=await service.profile()
        language=profile.preferred_language if profile else user.preferred_language
        view=await service.create_draft(DraftCreate(language=language if language in ('en','hi','mr','gu','te') else 'en',
            input_mode='text',draft_fields=DraftFields()),transaction=False)
        row.response_snapshot={**data,'draft_id':view['draft_id']};return 'start'
    if command=='STATUS':
        # Deliberately do not disclose case status or tracking identifiers externally.
        if value:await service.grievances(reference=value)
        return 'portal'
    if command=='CLARIFY':
        reference,sep,rest=value.partition(' ')
        version,sep2,answer=rest.partition(' ')
        if not sep or not sep2 or not version.isascii() or not version.isdigit() or len(version)>9 or not answer.strip() or len(answer)>4000:
            raise HTTPException(422,'Use CLARIFY reference version answer')
        result=await service.grievances(reference=reference)
        from backend.app.models.registry import Grievance
        g=await db.get(Grievance,UUID(result['grievance_id']))
        c=await db.get(GrievanceCategory,g.category_id)
        from backend.app.services.live_communication import eligible
        if not eligible(g,c):return 'portal'
        from backend.app.services.lifecycle import clarify
        await clarify(db,g.id,int(version),answer,actor,respond=True,transaction=False,external=True)
        return 'clarified'
    if not draft_id:return 'start'
    view=await service.recover_draft(draft_id)
    if view['status']=='submitted':return 'submitted'
    if command=='CONFIRM':
        if not value.isascii() or not value.isdigit() or len(value)>9 or int(value)!=view['version'] or view['missing_fields']:
            raise HTTPException(409,'Review current draft version first')
        fields=view['draft_fields']
        from backend.app.agents.assistance import protected_description
        c=await db.get(GrievanceCategory,UUID(fields['category_candidate']))
        if not c or c.sensitive or c.identity_hiding or protected_description(fields['description']):
            return 'portal'
        receipt=await service.confirm(draft_id,Confirm(expected_draft_version=view['version'],citizen_confirmed=True,
            confirmed_fields=DraftFields()),'external:'+str(event_key),transaction=False,external=True)
        pending=data.get('pending_evidence')
        if pending and pending.get('draft_id')==str(draft_id):
            from backend.app.services.civic_access import add_evidence
            from backend.app.api.v1.endpoints.civic_access import Evidence
            await add_evidence(db,UUID(receipt['grievance_id']),actor,Evidence(**pending['data'],consent=True),transaction=False)
            data.pop('pending_evidence',None)
            data.pop('evidence_draft',None)
            row.response_snapshot=data
        return 'submitted'
    fields={}
    if command=='DESC' and 0<len(value)<=5000:
        fields['description']=value
        # A description edit invalidates earlier routing; explicit category confirmation is required again.
        fields['category_candidate']=None
        from backend.app.agents.adaptive_intake import locality_proposal
        proposal=locality_proposal(value)
        if proposal and not view['draft_fields'].get('locality_reference'):fields['locality_reference']=proposal
    elif command=='LOC' and 0<len(value)<=100:fields['locality_reference']=value
    elif command=='CAT' and 0<len(value)<=180:
        category=await pick_category(db,category_key(value))
        if category is None:
            row.response_snapshot={**data,'category_suggestions':await category_suggestions(db,value)}
            return 'category_retry'
        fields['category_candidate']=category.id
    else:raise HTTPException(422,'Invalid command')
    updated=await service.update_draft(draft_id,DraftUpdate(expected_draft_version=view['version'],
        draft_fields=DraftFields(**fields)),transaction=False)
    outcome=next_prompt(updated)
    snapshot=dict(row.response_snapshot or {})
    snapshot.pop('category_suggestions',None)
    snapshot.pop('review_version',None)
    if outcome=='review':snapshot['review_version']=updated['version']
    row.response_snapshot=snapshot
    return outcome

async def receive(db,channel,sender,body,event_key,attachment=None):
    if channel not in CHANNELS:return
    from backend.app.agents.tracing import trace_step
    with trace_step(channel+'_intake',uuid5(NAMESPACE_URL,f'jansahayak:external-turn:{channel}:{event_key}').hex):
        return await _receive(db,channel,sender,body,event_key,attachment)

async def _receive(db,channel,sender,body,event_key,attachment=None):
    if not available(channel):return
    parsed=parse(body)
    natural = channel in ('sms','whatsapp') and isinstance(body,str) and 0<len(body.strip())<=5000 and not body.strip().startswith('JS ')
    if attachment is not None and channel=='whatsapp':
        natural=True;parsed=None;body=''
    if not parsed and not natural:return
    token,command,value=parsed if parsed else (None,'ANSWER',body.strip())
    uid=await sender_owner(db,channel,sender)
    if not uid or not await consent.allowed(db,uid,channel,claim=True):return
    await session_lock(db,uid,channel)
    row=await get_session(db,uid,channel)
    if not row or row.status!='active' or not row.expires_at or row.expires_at<=datetime.now(timezone.utc):return
    if (row.response_snapshot or {}).get('binding')!=consent.fingerprint(channel,await session_target(db,uid,channel)):return
    if natural:
        if not (row.response_snapshot or {}).get('whatsapp_authenticated'):return
    elif not hmac.compare_digest(row.request_hash,digest(token)):return
    session_hash=row.request_hash
    actor,user=await citizen_actor(db,uid)
    if not actor:return
    now=datetime.now(timezone.utc)
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':'external-turn:'+str(uid)})
    recent=await db.scalar(select(func.count()).select_from(IdempotencyRecord).where(
        IdempotencyRecord.scope==f'communication:turn:{uid}',IdempotencyRecord.created_at>=now-timedelta(minutes=1)))
    if recent>=8:return
    claimed=await db.scalar(insert(IdempotencyRecord).values(scope=f'communication:turn:{uid}',idempotency_key=str(event_key),
        request_hash=digest(str(event_key)),status='completed',response_snapshot={},expires_at=now+timedelta(days=30))
        .on_conflict_do_nothing(index_elements=['scope','idempotency_key']).returning(IdempotencyRecord.id))
    if not claimed:return
    try:
        async with db.begin_nested():
            if attachment is not None:
                command='EVIDENCE'
                snapshot=dict(row.response_snapshot or {})
                gid=snapshot.get('evidence_gid')
                draft_target=snapshot.get('evidence_draft')
                if not gid and not draft_target:raise HTTPException(422,'Evidence consent required')
                from backend.app.services.civic_access import evidence_case,add_evidence
                from backend.app.api.v1.endpoints.civic_access import Evidence
                if gid:await evidence_case(db,UUID(gid),actor,True)
                else:
                    draft=await CitizenService(db,uid).owned_draft(UUID(draft_target),True)
                    if draft.draft_status=='submitted' or snapshot.get('draft_id')!=draft_target:raise HTTPException(409,'Draft unavailable')
                from backend.app.services.whatsapp_evidence import evidence_data
                data=Evidence(**await evidence_data(attachment),consent=True)
                if gid:await add_evidence(db,UUID(gid),actor,data,transaction=False)
                else:
                    previous=snapshot.get('pending_evidence') or {}
                    merged=dict(previous.get('data',{})) if previous.get('draft_id')==draft_target else {}
                    merged.update(data.model_dump(exclude_none=True,exclude={'consent'}))
                    snapshot['pending_evidence']={'draft_id':draft_target,'data':merged}
                    snapshot.pop('evidence_draft',None)
                    draft.version+=1
                snapshot.pop('evidence_gid',None)
                row.response_snapshot=snapshot
                code='evidence_saved' if gid else 'draft_evidence_saved'
            elif natural:
                draft_id=(row.response_snapshot or {}).get('draft_id')
                if not draft_id:
                    await step(db,actor,user,row,'START','',event_key)
                    command,value=natural_command(value,'start')
                else:
                    view=await CitizenService(db,uid).recover_draft(UUID(draft_id))
                    command,value=natural_command(value,next_prompt(view))
                    if command=='CONFIRM' and not value:
                        reviewed=(row.response_snapshot or {}).get('review_version')
                        if reviewed==view['version']:value=str(reviewed)
                if command=='START':value=''
            if attachment is None:
                code=await step(db,actor,user,row,command,value,event_key)
            if channel in ('sms','whatsapp') and not natural:
                row.response_snapshot={**(row.response_snapshot or {}),'whatsapp_authenticated':True}
            await db.flush()
    except HTTPException as exc:
        if exc.status_code>=500:raise
        code='portal' if exc.detail=='Continue securely in the portal' else 'invalid'
    except ValueError:
        code='invalid'
    # Re-read after a savepoint rollback, avoiding expired ORM attributes.
    user=await db.get(User,uid)
    profile=await CitizenService(db,uid).profile()
    row=await get_session(db,uid,channel)
    fallback=(row.response_snapshot or {}).get('language') or (profile.preferred_language if profile else user.preferred_language)
    lang=detect_language(value,fallback) if command in ('DESC','LOC','CAT') and code!='invalid' else fallback
    row.response_snapshot={**(row.response_snapshot or {}),'language':lang}
    suggestions=(row.response_snapshot or {}).get('category_suggestions',[]) if code=='category_retry' else []
    await queue_reply(db,uid,channel,code,lang,event_key,session_hash,suggestions)
    rid=uuid5(NAMESPACE_URL,f'jansahayak:external-turn:{event_key}')
    db.add(AgentRun(id=rid,agent_name='external_intake',agent_version='1',model_provider='local',
        model_name='typed-conversation',status='failed' if code=='invalid' else 'completed',input_summary={'channel':channel,'command':command},
        output_summary={'outcome':code},started_at=now,completed_at=datetime.now(timezone.utc)))
    await db.flush()
    db.add_all([AgentToolCall(agent_run_id=rid,tool_name='external_'+command.lower(),tool_version='1',
        status='failed' if code=='invalid' else 'completed',input_summary={},output_summary={'outcome':code},
        duration_ms=max(0,int((datetime.now(timezone.utc)-now).total_seconds()*1000))),
        AIActionLog(agent_run_id=rid,actor_type='AI_SYSTEM',action_name='external_intake.'+command.lower(),
        subject_type='communication',policy_outcome='verified_citizen_capability',
        sanitized_summary='Authorized typed external intake turn; no raw content in audit.',outcome='success' if code!='invalid' else 'rejected')])
