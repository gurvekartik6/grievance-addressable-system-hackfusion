from datetime import datetime,timezone
import hashlib,hmac,json
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services.external_intake import parse,prompt,next_prompt
from backend.app.services import n8n_completion

def test_typed_message_parser():
    key='a'*43
    assert parse('JS '+key+' DESC road issue')==(key,'DESC','road issue')
    assert parse('JS '+key+' RUN command') is None
    assert parse('CONFIRM 1') is None
    assert parse('JS '+key+' DESC '+'x'*6001) is None

def test_prompt_no_raw_content_and_languages():
    assert next_prompt({'draft_fields':{}})=='start'
    assert next_prompt({'draft_fields':{'description':'issue'}})=='location'
    assert next_prompt({'draft_fields':{'description':'issue','locality_reference':'ward'}})=='category'
    for lang in ('en','hi','mr','gu','te'):
        assert prompt('review',lang)

def test_signed_n8n_completion(monkeypatch):
    secret='x'*32
    monkeypatch.setattr(n8n_completion.settings,'live_channels',True)
    monkeypatch.setattr(n8n_completion.settings,'n8n_callback_secret',secret)
    nid,eid=uuid4(),uuid4()
    raw=json.dumps({'dispatch_id':str(nid),'event_id':str(eid),'status':'completed'}).encode()
    stamp=str(int(datetime.now(timezone.utc).timestamp()))
    sig='sha256='+hmac.new(secret.encode(),stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    headers={'x-jansahayak-timestamp':stamp,'x-jansahayak-signature':sig}
    assert n8n_completion.verify(raw,headers)==(nid,eid,'completed')
    with pytest.raises(HTTPException):n8n_completion.verify(raw+b' ',headers)
