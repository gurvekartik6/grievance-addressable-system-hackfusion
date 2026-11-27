import asyncio
from uuid import uuid4
from datetime import datetime, timezone, timedelta
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from backend.app.core.auth import Principal
from backend.app.core.config import settings
from backend.app.main import app
from scripts.ingest import stable_id


def test_scopes():
    a,b=uuid4(),uuid4()
    actor=Principal(frozenset({('department:write',a),('category:read',None)}))
    assert actor.allows('department:write',a)
    assert not actor.allows('department:write',b)
    assert not actor.allows('department:write')
    assert actor.allows('category:read')


def test_reads_protected():
    with TestClient(app) as c:
        for path in ('departments','categories'):
            assert c.get('/api/v1/'+path).status_code==401


def test_access_token_validation(monkeypatch):
    from backend.app.core.auth import verify_token
    from fastapi.security import HTTPAuthorizationCredentials
    from fastapi import HTTPException
    import pytest
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    monkeypatch.setattr(settings,'oidc_public_key',key.public_key())
    monkeypatch.setattr(settings,'oidc_issuer','https://issuer.invalid')
    monkeypatch.setattr(settings,'oidc_audience','api')
    now=datetime.now(timezone.utc)
    claims=dict(sub='user',iss=settings.oidc_issuer,aud='api',iat=now,exp=now+timedelta(minutes=5))
    def verify(claims):
        token=jwt.encode(claims,key,algorithm='RS256')
        return asyncio.run(verify_token(HTTPAuthorizationCredentials(scheme='Bearer',credentials=token)))
    assert verify(claims)=='user'
    for altered in ({**claims,'aud':'wrong'},{**claims,'exp':now-timedelta(seconds=1)},{**claims,'iss':'wrong'}):
        with pytest.raises(HTTPException) as e: verify(altered)
        assert e.value.status_code==401


def test_stable_ids():
    assert stable_id('history','1')==stable_id('history','1')
    assert stable_id('history','1')!=stable_id('category','1')
