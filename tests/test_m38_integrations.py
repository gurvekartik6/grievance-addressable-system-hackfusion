from types import SimpleNamespace
from urllib.parse import parse_qs
import pytest
from backend.app.services import live_communication as live

@pytest.fixture
def sms_config(monkeypatch):
    for key,value in {'twilio_account_sid':'AC'+'1'*32,'twilio_api_key_sid':'SK'+'2'*32,
        'twilio_api_key_secret':'synthetic-key','twilio_messaging_service_sid':'MG'+'3'*32,
        'live_recipient_allowlist':{'approved':{'sms':'+15555550100'}}}.items():
        monkeypatch.setattr(live.settings,key,value)

def test_sms_opt_in_and_config(monkeypatch,sms_config):
    assert live.destination('approved','sms')=='+15555550100'
    assert live.destination('unknown','sms') is None
    monkeypatch.setattr(live.settings,'twilio_api_key_secret','')
    assert live.destination('approved','sms') is None

def test_sms_generic_payload_and_acceptance(monkeypatch,sms_config):
    def post(url,headers,body,content_type):
        assert url.startswith('https://api.twilio.com/')
        assert headers['Authorization'].startswith('Basic ')
        assert content_type=='application/x-www-form-urlencoded'
        fields=parse_qs(body.decode())
        assert set(fields)=={'To','MessagingServiceSid','Body'}
        assert fields['To']==['+15555550100']
        assert 'private-case' not in fields['Body'][0]
        return {'sid':'SM'+'4'*32,'status':'accepted'}
    monkeypatch.setattr(live,'post_body',post)
    assert live.send('sms','+15555550100','private-case','test','event')=='SM'+'4'*32

@pytest.mark.parametrize('response',[{'sid':'SM'+'4'*32,'status':'failed'},{'sid':'fake','status':'queued'},{}])
def test_sms_invalid_receipt(monkeypatch,sms_config,response):
    monkeypatch.setattr(live,'post_body',lambda *args:response)
    with pytest.raises(ValueError):
        live.send('sms','+15555550100','event','test','event')

def test_invalid_n8n_configuration(monkeypatch):
    monkeypatch.setattr(live.settings,'n8n_webhook_token','test')
    for url in ('https://[invalid','https://host:invalid','http://host','https://user:pass@host','https://host/#fragment'):
        monkeypatch.setattr(live.settings,'n8n_webhook_url',url)
        assert not live.n8n_ready()

@pytest.mark.asyncio
async def test_integration_evidence_requires_admin():
    from backend.app.api.v1.endpoints.operations import integrations
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await integrations(actor=SimpleNamespace(user_id=None),db=None)
    assert exc.value.status_code==403

@pytest.mark.asyncio
async def test_integration_evidence_has_no_provider_details(sms_config):
    from backend.app.api.v1.endpoints.operations import integrations
    class DB:
        async def execute(self,query):
            return SimpleNamespace(all=lambda:[('sms','provider_accepted',2),('sms','delivery_unknown',1)])
    actor=SimpleNamespace(user_id='admin',allows=lambda permission:permission=='intelligence:admin')
    result=await integrations(actor=actor,db=DB())
    sms=next(row for row in result['channels'] if row['channel']=='sms')
    assert sms=={'channel':'sms','configured':True,'counts':{'pending':0,'provider_accepted':2,'delivery_unknown':1,'failed':0,'delivered':0,'workflow_completed':0,'workflow_failed':0}}
    assert 'synthetic-key' not in repr(result)
    assert '+15555550100' not in repr(result)
