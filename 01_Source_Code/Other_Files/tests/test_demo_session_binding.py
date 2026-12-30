"""Isolated authentication rejects unbound or outdated credential versions."""
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
import jwt
import pytest
from backend.app.services import demo_identity as identity

@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(identity.settings,'environment','testing')
    monkeypatch.setattr(identity.settings,'isolated_demo_mode',True)
    monkeypatch.setattr(identity.settings,'demo_signing_key','test-only-key-'*4)

def test_signed_token_binds_credential_version(isolated):
    uid=uuid4()
    token=identity.issue(uid,credential_hash='synthetic-hash')
    claims=identity.verified_claims(token)
    assert claims['sub']==str(uid)
    assert claims['cv']==sha256(b'synthetic-hash').hexdigest()
    assert claims['exp']<=claims['session_end']
    with pytest.raises(jwt.InvalidTokenError):
        identity.verify(identity.issue(uid))

@pytest.mark.asyncio
async def test_password_change_invalidates_access(isolated):
    uid=uuid4()
    user=SimpleNamespace(id=uid,is_active=True,is_service_account=False,email='citizen@jansahayak.example')
    db=SimpleNamespace(get=AsyncMock(return_value=user),
        scalar=AsyncMock(return_value=SimpleNamespace(response_snapshot={'hash':'new-hash'})))
    assert not await identity.credential_current(db,uid,sha256(b'old-hash').hexdigest())
    assert await identity.credential_current(db,uid,sha256(b'new-hash').hexdigest())
    user.is_active=False
    assert not await identity.credential_current(db,uid,sha256(b'new-hash').hexdigest())
