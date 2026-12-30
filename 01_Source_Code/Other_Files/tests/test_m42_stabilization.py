"""Regression contracts for M42. No provider or production I/O."""
from datetime import datetime,timezone
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from uuid import uuid4
import pytest
from fastapi import FastAPI,HTTPException,Request
from fastapi.testclient import TestClient
from backend.app.middleware.proposal_limit import ProposalLimitMiddleware
from backend.app.services import channel_consent,external_intake,provider_callbacks,execution_events
from backend.app.core.config import Settings

def test_mutation_body_limits():
    app=FastAPI()
    app.add_middleware(ProposalLimitMiddleware)
    @app.post('/submit')
    async def submit(request:Request):
        return {'size':len(await request.body())}
    @app.post('/resolution/propose')
    async def photo(request:Request):
        return {'size':len(await request.body())}
    @app.post('/webhooks/provider')
    async def webhook(request:Request):
        return {'size':len(await request.body())}
    with TestClient(app) as client:
        assert client.post('/submit',content=b'abc').json()=={'size':3}
        assert client.post('/submit',content=b'x'*1048577).status_code==413
        assert client.post('/resolution/propose',content=b'x'*600001).status_code==413
        assert client.post('/webhooks/provider',content=b'x'*131073).status_code==413

@pytest.mark.asyncio
async def test_revoked_session_keeps_draft_but_invalidates_capability(monkeypatch):
    old='a'*64
    row=NS(status='active',expires_at=datetime.now(timezone.utc),request_hash=old,
        response_snapshot={'draft_id':str(uuid4())})
    monkeypatch.setattr(external_intake,'session_lock',AsyncMock())
    monkeypatch.setattr(external_intake,'get_session',AsyncMock(return_value=row))
    before=dict(row.response_snapshot)
    await channel_consent.revoke_session(None,uuid4(),'sms')
    assert row.status=='revoked' and row.expires_at is None
    assert row.request_hash!=old and row.response_snapshot==before

def test_callback_terminal_audit_is_idempotent():
    records=[]
    db=NS(add=records.append)
    n=NS(id=uuid4(),status='provider_accepted',last_error=None,channel='email')
    provider_callbacks.record_terminal(db,n,'delivered')
    provider_callbacks.record_terminal(db,n,'failed')
    assert n.status=='delivered' and len(records)==2
    assert records[0].actor_type=='AI_SYSTEM'
    assert records[1].event_type=='communication.delivery_status'

def test_invalid_production_flags_rejected():
    with pytest.raises(ValueError):
        Settings(environment='development',external_intake_enabled=True,live_channels=False)
    with pytest.raises(ValueError):
        Settings(environment='development',production_auto_assignment=True)

@pytest.mark.asyncio
async def test_optional_dispatch_conflict_preserves_event_path():
    from contextlib import asynccontextmanager
    @asynccontextmanager
    async def nested():
        yield
    records=[]
    db=NS(begin_nested=nested,add=records.append,flush=AsyncMock())
    event=NS(aggregate_id=uuid4())
    action=AsyncMock(side_effect=HTTPException(409,'Current human approval required'))
    await execution_events.optional_dispatch(db,event,action,'assignment_selection')
    assert len(records)==1 and records[0].outcome=='blocked'
