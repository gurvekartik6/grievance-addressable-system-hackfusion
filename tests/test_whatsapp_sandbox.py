from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode
from uuid import uuid4

import pytest
from fastapi import HTTPException
from twilio.request_validator import RequestValidator
from backend.app.services import channel_consent as consent, live_communication as live
from backend.app.services import provider_callbacks as callbacks, whatsapp_sandbox as wa
from backend.app.models.registry import Citizen, Department, Grievance, GrievanceCategory, Notification, OutboxEvent, User

PHONE = '+12025550111'


@pytest.fixture(autouse=True)
def configure(monkeypatch):
    for key, value in dict(live_channels=True, twilio_whatsapp_from=wa.SENDER,
            twilio_account_sid='AC'+'1'*32, twilio_api_key_sid='SK'+'2'*32,
            twilio_api_key_secret='test',twilio_auth_token='test-token', sms_service_number=PHONE,
            twilio_messaging_service_sid='MG'+'3'*32, communication_binding_secret='x'*32,
            twilio_webhook_url='https://example.org'+live.settings.api_v1_prefix+'/webhooks/twilio').items():
        monkeypatch.setattr(live.settings,key,value)
    monkeypatch.setattr('backend.app.agents.tracing.langfuse_enabled',lambda:False)


@pytest.mark.asyncio
async def test_signed_inbound_and_replay(monkeypatch):
    fields={'To':'whatsapp:'+wa.SENDER,'From':'whatsapp:'+PHONE,'Body':'Hi',
            'AccountSid':live.settings.twilio_account_sid,'MessageSid':'SM'+'9'*32}
    signature=RequestValidator('test-token').compute_signature(live.settings.twilio_webhook_url,fields)
    raw=urlencode(fields).encode()
    headers={'x-twilio-signature':signature}
    with pytest.raises(HTTPException):
        callbacks.verify_twilio(raw.replace(b'Hi',b'No'),headers)
    verified=callbacks.verify_twilio(raw,headers)
    now=datetime.now(timezone.utc).replace(microsecond=0)
    source=dict(direction='inbound',sid=fields['MessageSid'],account_sid=fields['AccountSid'],
                to=fields['To'],body='Hi',date_created=format_datetime(now),**{'from':fields['From']})
    monkeypatch.setattr(wa,'lookup',lambda sid:source)
    db=AsyncMock()
    db.scalar.return_value=None
    assert await callbacks.twilio_event(db,verified)
    stmt=db.execute.await_args.args[0]
    assert stmt.compile().params['expires_at']==now+timedelta(hours=24)
    assert 'ON CONFLICT' in str(stmt.compile())
    source['direction']='outbound-api'
    with pytest.raises(HTTPException):
        await callbacks.twilio_event(db,verified)


@pytest.mark.asyncio
@pytest.mark.parametrize('minutes,expected',[(0,False),(-10,False),(5,True)])
async def test_window_boundary(minutes,expected):
    db=AsyncMock()
    db.scalar.return_value=datetime.now(timezone.utc)+timedelta(minutes=minutes)
    assert await wa.window_open(db,PHONE) is expected


@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['registration','closed','revoked','expired','duplicate','rate','timeout','changed','unassigned'])
async def test_worker(monkeypatch,mode):
    uid,gid,cid,nid,sid=[uuid4() for _ in range(5)]
    kind='lifecycle.closed' if mode=='closed' else 'grievance.submitted'
    binding=consent.fingerprint('whatsapp',PHONE)
    n=NS(id=nid,channel='whatsapp',citizen_id=cid,recipient_user_id=None,template_key=kind,
         status='provider_accepted' if mode=='duplicate' else 'pending',attempt_count=0,
         payload=dict(grievance_id=str(gid),event_id=str(sid),simulated=False,
                      binding='old' if mode=='changed' else binding))
    source=NS(aggregate_type='grievance',aggregate_id=gid,event_type=kind)
    dispatch=NS(id=uuid4(),aggregate_id=nid,aggregate_type='notification',status='pending',attempt_count=0)
    objects={Notification:n,OutboxEvent:source,Grievance:NS(citizen_id=cid,category_id=uuid4(),
        public_reference='JS-123',status='closed' if mode=='closed' else 'submitted',
        priority='routine',due_at=None,description='private complaint',identity_hidden=False,is_sensitive=False),
        GrievanceCategory:NS(sensitive=False,identity_hiding=False,name='Pipeline leakage',
        responsible_department_id=None if mode=='unassigned' else uuid4()),
        Department:NS(name='Water Supply'),Citizen:NS(user_id=uid),
        User:NS(is_active=True,is_service_account=False,preferred_language='en')}
    db=Mock()
    db.begin=lambda:nullcontext()
    db.get=AsyncMock(side_effect=lambda model,key:objects[model])
    db.scalar=AsyncMock(side_effect=[dispatch,dispatch,n])
    monkeypatch.setattr(consent,'outbound_target',AsyncMock(return_value=PHONE))
    monkeypatch.setattr(consent,'lock',AsyncMock())
    monkeypatch.setattr(consent,'row_for',AsyncMock(return_value=NS(request_hash=binding,
        status='revoked' if mode=='revoked' else 'verified')))
    monkeypatch.setattr(wa,'window_open',AsyncMock(return_value=mode!='expired'))
    monkeypatch.setattr(callbacks,'receipt_lock',AsyncMock())
    monkeypatch.setattr(callbacks,'apply_early_observation',AsyncMock())
    post=Mock(return_value={'sid':'SM'+'a'*32,'status':'queued'})
    if mode=='rate':post.side_effect=HTTPError('https://example.org',429,'limit',{},None)
    if mode=='timeout':post.side_effect=TimeoutError()
    monkeypatch.setattr(live,'post_body',post)
    assert await live.process_live_one(lambda:nullcontext(db))
    if mode in ('revoked','expired','duplicate','changed'):
        post.assert_not_called()
    elif mode=='rate':
        assert dispatch.status=='pending' and dispatch.attempt_count==1
    elif mode=='timeout':
        assert dispatch.status=='dead_letter' and n.status=='delivery_unknown'
    else:
        assert n.status=='provider_accepted'
        fields=parse_qs(post.call_args.args[2].decode())
        assert fields['From']==['whatsapp:'+wa.SENDER] and fields['To']==['whatsapp:'+PHONE]
        assert fields['StatusCallback']==[live.settings.twilio_webhook_url]
        assert 'ContentSid' not in fields and 'JS-123' in fields['Body'][0]
        assert 'private complaint' not in fields['Body'][0]


@pytest.mark.asyncio
@pytest.mark.parametrize('status,outcome',[('delivered','delivered'),('read','delivered'),('undelivered','failed')])
async def test_signed_delivery_status(monkeypatch,status,outcome):
    sid='SM'+'4'*32
    fields={'MessageStatus':status,'AccountSid':live.settings.twilio_account_sid,
            'MessageSid':sid,'To':'whatsapp:'+PHONE,'From':'whatsapp:'+wa.SENDER}
    sig=RequestValidator('test-token').compute_signature(live.settings.twilio_webhook_url,fields)
    verified=callbacks.verify_twilio(urlencode(fields).encode(),{'x-twilio-signature':sig})
    db=AsyncMock()
    observation=NS(status='delivered',response_snapshot={})
    monkeypatch.setattr(callbacks,'observe',AsyncMock())
    monkeypatch.setattr(callbacks,'receipt_row',AsyncMock(return_value=observation))
    assert not await callbacks.twilio_event(db,verified)
    callbacks.observe.assert_awaited_once_with(db,'whatsapp',sid,outcome)
    assert ('read_at' in observation.response_snapshot)==(status=='read')


@pytest.mark.asyncio
async def test_unverified_phone_cannot_use_allowlist(monkeypatch):
    monkeypatch.setattr(live.settings,'isolated_demo_mode',False)
    monkeypatch.setattr('backend.app.services.contact_identity.bound',AsyncMock(return_value=False))
    uid=uuid4()
    monkeypatch.setattr(live.settings,'live_recipient_allowlist',{str(uid):{'whatsapp':PHONE}})
    db=AsyncMock()
    db.scalar.return_value=PHONE
    assert await consent.outbound_target(db,uid,'whatsapp') is None
