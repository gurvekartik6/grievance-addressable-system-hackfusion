from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from uuid import uuid4
import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.domain.grievance import validate_transition, sla_due, missing_fields
from backend.app.schemas.citizen import Confirm, DraftFields
from backend.app.services.citizen_service import CitizenService

@pytest.mark.parametrize('current,target',[('submitted','enrichment_pending'),('enrichment_pending','triage'),('enrichment_delayed','triage')])
def test_transitions(current,target):
    validate_transition(current,target)

@pytest.mark.parametrize('current,target',[('submitted','closed'),('triage','assigned'),('human_review','resolved')])
def test_forbidden_transitions(current,target):
    with pytest.raises(ValueError): validate_transition(current,target)

def test_sla():
    now=datetime.now(timezone.utc)
    assert sla_due(now,3)==now+timedelta(days=3)
    with pytest.raises(ValueError): sla_due(now,None)

def test_confirmation_required():
    with pytest.raises(ValidationError): Confirm(expected_draft_version=1,citizen_confirmed=False,confirmed_fields={})
    with pytest.raises(ValidationError): DraftFields(description='  ')
    assert len(missing_fields({}))==3

def test_stale_and_expired():
    row=SimpleNamespace(draft_status='awaiting_citizen_confirmation',version=2,expires_at=None)
    with pytest.raises(HTTPException): CitizenService.check_editable(row,1)
    row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    with pytest.raises(HTTPException): CitizenService.check_editable(row,2)

def test_citizen_endpoints_require_login():
    with TestClient(app) as c:
        assert c.get('/api/v1/citizen/grievances').status_code==401
        assert c.get('/api/v1/me').status_code==401


@pytest.mark.asyncio
async def test_grievance_list_filters_by_tracking_reference_prefix():
    from sqlalchemy.dialects import postgresql

    class QueryDB:
        statement = None

        async def execute(self, statement):
            self.statement = statement
            return SimpleNamespace(all=lambda: [])

    db = QueryDB()
    service = CitizenService(db, uuid4())
    assert await service.grievances(prefix="JS-ABC") == []

    compiled = db.statement.compile(dialect=postgresql.dialect())
    assert "public_reference LIKE" in str(compiled)
    assert "JS-ABC" in compiled.params.values()
