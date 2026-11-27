from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services import lifecycle

@pytest.mark.asyncio
async def test_clarification_rejects_stale_version(monkeypatch):
    g=SimpleNamespace(version=2,status='triage',is_sensitive=False,identity_hidden=False)
    c=SimpleNamespace(sensitive=False,identity_hiding=False)
    monkeypatch.setattr(lifecycle,'context',AsyncMock(return_value=(g,c,uuid4())))
    db=MagicMock(); db.begin.return_value.__aenter__=AsyncMock(); db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    actor=SimpleNamespace(user_id=uuid4(),allows=lambda *args:True)
    with pytest.raises(HTTPException) as e:
        await lifecycle.clarify(db,uuid4(),1,'Please clarify',actor)
    assert e.value.status_code==409
    db.add.assert_not_called()
