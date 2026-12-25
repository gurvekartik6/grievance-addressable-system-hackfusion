import json
import pytest
from backend.app.services import n8n_delivery_status as status

def test_config_requires_https_and_token(monkeypatch):
    monkeypatch.setattr(status.settings,"n8n_delivery_status_webhook_token","token")
    monkeypatch.setattr(status.settings,"n8n_delivery_status_webhook_url","http://example.test/hook")
    assert not status.configured()
    monkeypatch.setattr(status.settings,"n8n_delivery_status_webhook_url","https://example.test/hook")
    assert status.configured()
    monkeypatch.setattr(status.settings,"n8n_delivery_status_webhook_token","")
    assert not status.configured()

def test_post_status_requires_matching_ack(monkeypatch):
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def read(self,size):return b'{"received":true,"event_id":"evt-1"}'
    class Opener:
        def open(self,request,timeout):
            assert request.get_header("Authorization")=="Bearer secret"
            assert request.get_header("Idempotency-key")=="evt-1"
            assert json.loads(request.data)["status"]=="SUCCEEDED"
            return Response()
    monkeypatch.setattr(status,"build_opener",lambda *args:Opener())
    assert status.post_status("https://n8n.example/hook","secret","evt-1",{"status":"SUCCEEDED"})

def test_mismatched_ack_rejected(monkeypatch):
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def read(self,size):return b'{"received":true,"event_id":"other"}'
    class Opener:
        def open(self,request,timeout):return Response()
    monkeypatch.setattr(status,"build_opener",lambda *args:Opener())
    with pytest.raises(ValueError):status.post_status("https://n8n.example/hook","secret","evt-1",{"status":"FAILED"})
