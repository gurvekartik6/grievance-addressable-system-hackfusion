from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services import resolution as service

@pytest.fixture
def setup(monkeypatch):
    actor=NS(user_id=uuid4(),allows=lambda *args: True)
    g=NS(id=uuid4(),citizen_id=uuid4(),version=3,status="in_progress",is_sensitive=False,identity_hidden=False)
    c=NS(id=uuid4(),sensitive=False,identity_hiding=False)
    p=NS(id=uuid4(),version=1,rules={})
    db=MagicMock()
    db.begin.return_value.__aenter__=AsyncMock()
    db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    db.get=AsyncMock(return_value=NS(user_id=actor.user_id))
    db.scalar=AsyncMock(return_value=None)
    db.scalars=AsyncMock(return_value=NS(all=lambda:[NS(id=uuid4(),status="completed")]))
    monkeypatch.setattr(service,"context",AsyncMock(return_value=(g,c,uuid4())))
    monkeypatch.setattr(service,"active_policy",AsyncMock(return_value=p))
    monkeypatch.setattr(service,"evaluate",lambda *args:{})
    monkeypatch.setattr(service,"approved",AsyncMock(return_value=p))
    return db,g,p,actor

@pytest.mark.asyncio
async def test_proposal_requires_completed_orders(setup):
    db,g,p,actor=setup
    db.scalars.return_value=NS(all=lambda:[NS(status="in_progress")])
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=3,text="Work verified"),actor,"propose")
    assert exc.value.status_code==409
    assert g.status=="in_progress"
    db.add.assert_not_called()

@pytest.mark.asyncio
async def test_proposal_and_independent_approval(setup):
    db,g,p,actor=setup
    result=await service.operate(db,g.id,NS(version=3,text="Work verified"),actor,"propose")
    assert result["status"]=="resolution_proposed"
    assert g.version==4
    r=db.add.call_args.args[0]
    db.scalar.return_value=r
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=4,text=""),actor,"approve")
    assert exc.value.status_code==403
    reviewer=NS(user_id=uuid4(),allows=lambda *args:True)
    result=await service.operate(db,g.id,NS(version=4,text=""),reviewer,"approve")
    assert result["status"]=="resolved"
    assert g.version==5

@pytest.mark.asyncio
@pytest.mark.parametrize("action,target",[("accept","closed"),("dispute","disputed")])
async def test_citizen_resolution_actions(setup,action,target):
    db,g,p,actor=setup
    g.status="resolved"
    r=NS(id=uuid4(),citizen_confirmed=False)
    db.scalar.return_value=r
    outsider=NS(user_id=uuid4(),allows=lambda *args:True)
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=3,text="Still unresolved"),outsider,action)
    assert exc.value.status_code==403
    result=await service.operate(db,g.id,NS(version=3,text="Still unresolved"),actor,action)
    assert result["status"]==target
    assert r.citizen_confirmed==(action=="accept")
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=3,text="Replay"),actor,action)
    assert exc.value.status_code==409
