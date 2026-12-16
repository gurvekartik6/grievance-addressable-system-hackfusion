from types import SimpleNamespace as NS
from backend.app.services import live_communication as live

def test_protected_case_never_eligible():
    assert not live.eligible(NS(is_sensitive=True,identity_hidden=False),NS(sensitive=False,identity_hiding=False))
    assert not live.eligible(NS(is_sensitive=False,identity_hidden=False),NS(sensitive=False,identity_hiding=True))

def test_allowlist_and_synthetic_address(monkeypatch):
    monkeypatch.setattr(live.settings,'live_recipient_allowlist',{'test':{'email':'demo@example.invalid'}})
    monkeypatch.setattr(live.settings,'resend_api_key','not-a-real-key')
    monkeypatch.setattr(live.settings,'resend_from_email','sender@example.test')
    assert live.destination('test','email') is None
    assert live.destination('unapproved','email') is None

def test_n8n_requires_explicit_ack(monkeypatch):
    monkeypatch.setattr(live,'post_json',lambda *args:{'accepted':True,'dispatch_id':'wrong'})
    import pytest
    with pytest.raises(ValueError):live.send('n8n',None,'execution.officer_designated','correct','event')
