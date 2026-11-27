from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.auth import Principal
from backend.app.domain.policy import evaluate
from backend.app.services.governance import authorize

@pytest.mark.parametrize('sensitive,hidden',[(False,False),(True,False),(False,True)])
def test_policy(sensitive,hidden):
    g=SimpleNamespace(is_sensitive=sensitive,identity_hidden=hidden)
    c=SimpleNamespace(sensitive=False,identity_hiding=False)
    r=evaluate({'schema_version':1,'require_human_review':True},g,c)
    assert r['sensitive']==(sensitive or hidden) and not r['auto_close_allowed']
    with pytest.raises(ValueError): evaluate({},g,c)

def test_scope():
    d=uuid4(); a=Principal(frozenset({('review:decide',d)}),uuid4())
    authorize(a,d,False)
    with pytest.raises(HTTPException): authorize(a,d,True)
    with pytest.raises(HTTPException): authorize(a,uuid4(),False)

def test_review_auth():
    with TestClient(app) as c: assert c.get('/api/v1/officer/review-tasks').status_code==401
