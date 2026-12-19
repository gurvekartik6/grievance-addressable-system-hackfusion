from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.services import resolution as service
from backend.app.core.auth import Principal

@pytest.fixture
def setup(monkeypatch):
    actor=Principal(frozenset({('execution:write',None),('review:decide',None),('review:sensitive',None),('citizen:self',None)}),uuid4())
    g=NS(id=uuid4(),citizen_id=uuid4(),version=3,status="in_progress",is_sensitive=False,identity_hidden=False)
    c=NS(id=uuid4(),sensitive=False,identity_hiding=False)
    p=NS(id=uuid4(),version=1,rules={})
    db=MagicMock()
    db.begin.return_value.__aenter__=AsyncMock()
    db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    db.get=AsyncMock(return_value=NS(user_id=actor.user_id))
    db.scalar=AsyncMock(return_value=None)
    order=NS(id=uuid4(),status='completed',department_id=uuid4())
    db.scalars=AsyncMock(return_value=NS(all=lambda:[order]))
    monkeypatch.setattr(service,'acknowledged_assignment',AsyncMock(return_value=NS(assigned_at=None,assignee_user_id=actor.user_id)))
    monkeypatch.setattr(service,'cycle_order_filter',lambda a: True)
    monkeypatch.setattr(service,'unfinished_support',lambda routes,orders:False)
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
    order=db.scalars.return_value.all()[0]
    with pytest.raises(HTTPException) as missing:
        await service.operate(db,g.id,NS(version=3,text='Work verified'),actor,'propose')
    assert missing.value.status_code==422
    result=await service.operate(db,g.id,NS(version=3,text="Work verified",evidence_items=[NS(order_id=order.id,observation='Synthetic observation')]),actor,"propose")
    assert result["status"]=="resolution_proposed"
    assert g.version==4
    r=db.add.call_args.args[0]
    db.scalar.return_value=r
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=4,text=""),actor,"approve")
    assert exc.value.status_code==403
    reviewer=Principal(frozenset({('review:decide',None),('review:sensitive',None)}),uuid4())
    assignment=NS(status="assigned",version=1,completed_at=None)
    db.scalars.return_value=NS(all=lambda:[assignment])
    result=await service.operate(db,g.id,NS(version=4,text=""),reviewer,"approve")
    assert result["status"]=="resolved"
    assert g.version==5
    assert assignment.status=="completed" and assignment.version==2 and assignment.completed_at is not None

@pytest.mark.asyncio
@pytest.mark.parametrize("action,target",[("accept","closed"),("dispute","reopened")])
async def test_citizen_resolution_actions(setup,action,target):
    db,g,p,actor=setup
    g.status="resolved"
    r=NS(id=uuid4(),citizen_confirmed=False)
    db.scalar.return_value=r
    outsider=Principal(frozenset({('citizen:self',None)}),uuid4())
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=3,text="Still unresolved"),outsider,action)
    assert exc.value.status_code==403
    result=await service.operate(db,g.id,NS(version=3,text="Still unresolved"),actor,action)
    assert result["status"]==target
    assert r.citizen_confirmed==(action=="accept")
    with pytest.raises(HTTPException) as exc:
        await service.operate(db,g.id,NS(version=3,text="Replay"),actor,action)
    assert exc.value.status_code==409


@pytest.mark.asyncio
@pytest.mark.parametrize("valid",[True,False])
async def test_evidence_reference(setup,valid):
    db,g,p,actor=setup
    oid=uuid4()
    db.scalars.return_value=NS(all=lambda:[NS(id=oid,status="completed",department_id=g.id)])
    data=NS(version=3,text="Work verified",evidence_items=[NS(order_id=oid if valid else uuid4(),observation="Synthetic observation")])
    if not valid:
        with pytest.raises(HTTPException) as exc:
            await service.operate(db,g.id,data,actor,"propose")
        assert exc.value.status_code==422
        db.add.assert_not_called()
    else:
        await service.operate(db,g.id,data,actor,"propose")
        r=db.add.call_args.args[0]
        assert r.evidence["observations"][0]["order_id"]==str(oid)
        assert r.evidence["observations"][0]["recorded_by"]==str(actor.user_id)
        db.scalar.return_value=r
        g.status="in_progress"
        new_id=uuid4()
        db.scalars.return_value=NS(all=lambda:[NS(id=new_id,status="completed",department_id=g.id)])
        await service.operate(db,g.id,NS(version=g.version,text="Second repair",evidence_items=[NS(order_id=new_id,observation="New observation")]),actor,"propose")
        assert r.evidence["revisions"][0]["evidence"]["observations"][0]["observation"]=="Synthetic observation"
        assert r.evidence["observations"][0]["order_id"]==str(new_id)
