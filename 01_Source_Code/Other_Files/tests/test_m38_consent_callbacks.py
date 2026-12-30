from datetime import datetime,timedelta,timezone
from hashlib import sha256
import hmac
from types import SimpleNamespace as NS
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services import channel_consent as consent,provider_callbacks as callbacks

def test_fingerprint_and_duplicate_mapping(monkeypatch):
    uid=uuid4()
    monkeypatch.setattr(consent.settings,'communication_binding_secret','x'*32)
    monkeypatch.setattr(consent.settings,'live_recipient_allowlist',{str(uid):{'sms':'+15555550100'}})
    value=consent.fingerprint('sms','+15555550100')
    assert value and '+15555550100' not in value
    assert consent.unique_owner('sms','+15555550100')==uid
    monkeypatch.setattr(consent.settings,'live_recipient_allowlist',{str(uid):{'sms':'+15555550100'},str(uuid4()):{'sms':'+15555550100'}})
    assert consent.unique_owner('sms','+15555550100') is None

def test_expiry_revocation_and_changed_target():
    now=datetime.now(timezone.utc)
    row=NS(status='pending',request_hash='old',expires_at=now-timedelta(seconds=1))
    assert consent.state(row,'old')=='not_enabled'
    row.status='verified'
    assert consent.state(row,'new')=='not_enabled'
    row.status='revoked'
    assert consent.state(row,'old')=='revoked'

def test_meta_raw_signature(monkeypatch):
    monkeypatch.setattr(callbacks.settings,'live_channels',True)
    monkeypatch.setattr(callbacks.settings,'whatsapp_app_secret','test-key')
    raw=b'{"object":"whatsapp_business_account"}'
    sig='sha256='+hmac.new(b'test-key',raw,sha256).hexdigest()
    assert callbacks.verify_meta(raw,{'x-hub-signature-256':sig})['object']=='whatsapp_business_account'
    with pytest.raises(HTTPException):
        callbacks.verify_meta(raw+b' ',{'x-hub-signature-256':sig})

def test_terminal_status_no_regression():
    row=NS(status='provider_accepted',last_error=None)
    callbacks.apply_terminal(row,'delivered')
    callbacks.apply_terminal(row,'failed')
    assert row.status=='delivered'
