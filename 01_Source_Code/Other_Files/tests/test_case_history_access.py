from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import AsyncMock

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

class Rows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


@pytest.mark.asyncio
async def test_helpdesk_activity_reports_citizen_submission_without_exposing_draft_text(monkeypatch):
    operator_id, draft_id, category_id, department_id = uuid4(), uuid4(), uuid4(), uuid4()
    audit = SimpleNamespace(id=uuid4(), action="assisted.draft_created", actor_user_id=operator_id,
        subject_id=draft_id, created_at=datetime.now(timezone.utc))
    operator = SimpleNamespace(id=operator_id, display_name="Helpdesk operator")
    draft = SimpleNamespace(id=draft_id, draft_status="submitted",
        draft_payload={"fields":{"category_candidate":str(category_id),"description":"private grievance text"}})
    category = SimpleNamespace(id=category_id, name="Water leakage", responsible_department_id=department_id)
    department = SimpleNamespace(id=department_id, name="Water Supply Department")
    db = SimpleNamespace(scalars=AsyncMock(side_effect=[
        Rows([audit]), Rows([operator]), Rows([draft]), Rows([category]), Rows([department])
    ]))
    actor = SimpleNamespace(user_id=uuid4(), allows=lambda capability: capability == "intelligence:admin")
    monkeypatch.setattr(case_history, "field_only", lambda _actor: False)

    response = Response()
    result = await case_history.helpdesk_activity(response, offset=0, limit=50, actor=actor, db=db)
    item = result["items"][0]
    assert item["operator"] == "Helpdesk operator"
    assert item["category"] == "Water leakage"
    assert item["destination_department"] == "Water Supply Department"
    assert item["draft_status"] == "submitted"
    assert item["citizen_reviewed"] is True and item["submission_authorized"] is True
    assert "description" not in item and "draft_payload" not in item
    assert response.headers["Cache-Control"] == "no-store, private"
