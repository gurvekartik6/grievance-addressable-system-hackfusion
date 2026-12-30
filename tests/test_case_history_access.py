from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, Response

from backend.app.api.v1.endpoints import case_history


@pytest.mark.asyncio
async def test_case_history_requires_authenticated_actor():
    actor = SimpleNamespace(user_id=None, allows=lambda *_: False)
    with pytest.raises(HTTPException) as error:
        await case_history.case_history(uuid4(), Response(), actor=actor, db=object())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_helpdesk_activity_rejects_anonymous_actor():
    actor = SimpleNamespace(user_id=None, allows=lambda *_: False)
    with pytest.raises(HTTPException) as error:
        await case_history.helpdesk_activity(Response(), actor=actor, db=object())
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_field_only_administrator_cannot_read_helpdesk_activity(monkeypatch):
    actor = SimpleNamespace(user_id=uuid4(), allows=lambda capability: capability == "intelligence:admin")
    monkeypatch.setattr(case_history, "field_only", lambda _actor: True)
    with pytest.raises(HTTPException) as error:
        await case_history.helpdesk_activity(Response(), actor=actor, db=object())
    assert error.value.status_code == 403
