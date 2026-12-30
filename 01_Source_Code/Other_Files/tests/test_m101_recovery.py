from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services.outbox import retry_dead_letter, dead_letters

@pytest.fixture
def setup():
    db=MagicMock()
    db.begin.return_value.__aenter__=AsyncMock()
    db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    event=NS(id=uuid4(),status='dead_letter',published_at=None,attempt_count=5,event_type='lifecycle.closed',last_error='Handler failed')
    db.scalar=AsyncMock(return_value=event)
    db.scalars=AsyncMock(return_value=NS(all=lambda:[event]))
    actor=NS(user_id=uuid4(),allows=lambda code:code=='outbox:recover')
    return db,event,actor

@pytest.mark.asyncio
async def test_recovery_metadata_and_retry(setup):
    db,event,actor=setup
    assert await dead_letters(db,actor)==[{'id':str(event.id),'event_type':'lifecycle.closed','attempt_count':5,'retryable':True}]
    assert (await retry_dead_letter(db,event.id,5,actor))['status']=='pending'
    assert event.attempt_count==0 and event.last_error is None
    audit=db.add.call_args.args[0]
    assert audit.action=='outbox.retry' and audit.before_snapshot['attempt_count']==5
    with pytest.raises(HTTPException) as exc:
        await retry_dead_letter(db,event.id,5,actor)
    assert exc.value.status_code==409

@pytest.mark.asyncio
@pytest.mark.parametrize('condition',['unauthorized','published','stale','unsupported'])
async def test_recovery_rejects_invalid_requests(setup,condition):
    db,event,actor=setup
    if condition=='unauthorized': actor.allows=lambda code:False
    if condition=='published': event.status='published'
    if condition=='stale': event.attempt_count=6
    if condition=='unsupported': event.event_type='unknown'
    with pytest.raises(HTTPException) as exc:
        await retry_dead_letter(db,event.id,5,actor)
    assert exc.value.status_code==(403 if condition=='unauthorized' else 409)
    db.add.assert_not_called()
