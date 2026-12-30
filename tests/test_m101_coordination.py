from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.core.auth import Principal
from backend.app.services import execution as ex

@pytest.fixture
def setup(monkeypatch):
    gid,d,s,u= [uuid4() for _ in range(4)]
    g=NS(id=gid,status='assigned',version=3,is_sensitive=False,identity_hidden=False)
    c=NS(sensitive=False,identity_hiding=False)
    db=MagicMock()
    db.begin.return_value.__aenter__=AsyncMock()
    db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    db.get=AsyncMock(return_value=NS(is_active=True))
    db.scalar=AsyncMock(return_value=None)
    monkeypatch.setattr(ex,'context',AsyncMock(return_value=(g,c,d)))
    monkeypatch.setattr(ex,'approved',AsyncMock(return_value=NS(id=uuid4())))
    actor=Principal(frozenset({('execution:write',d),('execution:write',s)}),u)
    return db,g,c,d,s,actor

@pytest.mark.asyncio
async def test_support_request_requires_separate_acceptance_and_records_both_departments(setup):
    db,g,c,d,s,actor=setup
    route=NS(involvement_type='supporting',confirmation_status='suggested')
    event=NS(after_snapshot={'department_id':str(s),'requesting_department_id':str(d),
        'justification':'Specialist equipment is required','required_action':'Inspect the damaged cable'})
    db.scalar.side_effect=[None,None,route,event]
    request=NS(version=3,department_id=s,justification='Specialist equipment is required',
        required_action='Inspect the damaged cable')
    assert await ex.request_support(db,g.id,request,actor)=={'version':4,'status':'suggested'}
    created=db.add.call_args.args[0]
    assert created.confirmation_status=='suggested'
    first_audit=db.add_all.call_args_list[0].args[0][0]
    assert first_audit.action=='execution.support_requested'
    assert first_audit.after_snapshot['requesting_department_id']==str(d)
    assert await ex.request_support(db,g.id,NS(version=4,department_id=s),actor,accept=True)=={'version':5,'status':'confirmed'}
    assert route.confirmation_status=='confirmed'
    assert db.add_all.call_args.args[0][0].action=='execution.support_confirmed'

@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['wrong_department','stale','primary','sensitive'])
async def test_support_rejection(setup,mode):
    db,g,c,d,s,actor=setup
    if mode=='wrong_department': actor=Principal(frozenset({('execution:write',s)}),actor.user_id)
    if mode=='sensitive': g.is_sensitive=True
    with pytest.raises(HTTPException) as err:
        await ex.request_support(db,g.id,NS(version=2 if mode=='stale' else 3,department_id=d if mode=='primary' else s,justification='Specialist equipment is required',required_action='Inspect the damaged cable'),actor)
    assert err.value.status_code==(403 if mode in ('wrong_department','sensitive') else 409)
    db.add.assert_not_called()

@pytest.mark.asyncio
async def test_acknowledgement(setup):
    db,g,c,d,s,actor=setup
    a=NS(id=uuid4(),assignee_user_id=actor.user_id,accepted_at=None,version=1)
    db.scalar.return_value=a
    assert await ex.acknowledge(db,g.id,3,actor)=={'version':4}
    assert a.accepted_at is not None and a.version==2
    with pytest.raises(HTTPException) as err:
        await ex.acknowledge(db,g.id,4,actor)
    assert err.value.status_code==409

@pytest.mark.asyncio
async def test_other_officer_cannot_acknowledge(setup):
    db,g,c,d,s,actor=setup
    db.scalar.return_value=NS(assignee_user_id=uuid4())
    with pytest.raises(HTTPException) as err:
        await ex.acknowledge(db,g.id,3,actor)
    assert err.value.status_code==403
    db.add_all.assert_not_called()

@pytest.mark.asyncio
@pytest.mark.parametrize('eligible',[True,False])
async def test_designation_checks_grants(setup,eligible):
    db,g,c,d,s,actor=setup
    uid=uuid4()
    a=NS(id=uuid4(),assignee_user_id=None,version=1)
    db.scalar.side_effect=[a,NS(id=uid,is_active=True,is_service_account=False,email="user@staff.local.org"),uid,NS(is_available=True,max_active_workload=5),0]
    db.execute=AsyncMock(return_value=NS(all=lambda:[('execution:write',d if eligible else s)]))
    data=NS(version=3,assignee_user_id=uid,reason='Synthetic assignment')
    if eligible:
        assert (await ex.designate(db,g.id,data,actor))['version']==4
        assert a.assignee_user_id==uid
    else:
        with pytest.raises(HTTPException) as err:
            await ex.designate(db,g.id,data,actor)
        assert err.value.status_code==403
        assert a.assignee_user_id is None


@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['success','scoped_success','unconfirmed','duplicate','no_overdue','stale','unauthorized','completed'])
async def test_dependency_escalation(setup,mode):
    db,g,c,d,s,actor=setup
    oid=uuid4()
    prerequisite=NS(id=uuid4(),department_id=s)
    db.scalar.return_value=NS(id=oid,department_id=d,status='completed' if mode=='completed' else 'created')
    db.scalars=AsyncMock(side_effect=[NS(all=lambda:[] if mode=='no_overdue' else [prerequisite]),NS(all=lambda:[d] if mode=='unconfirmed' else [d,s]),NS(all=lambda:[NS(payload={'order_id':str(oid)})] if mode=='duplicate' else [])])
    if mode=='scoped_success':
        actor=Principal(frozenset({('execution:write',d)}),actor.user_id)
    if mode=='unauthorized':
        actor=Principal(frozenset({('execution:write',s)}),actor.user_id)
    data=NS(version=2 if mode=='stale' else 3)
    if mode in ('success','scoped_success'):
        assert await ex.escalate_dependency(db,g.id,oid,data,actor)=={'version':4,'escalated':True}
        audit,event=db.add_all.call_args.args[0]
        assert audit.action=='execution.dependency_escalated'
        assert event.payload['prerequisite_ids']==[str(prerequisite.id)]
        assert g.status=='assigned'
    else:
        with pytest.raises(HTTPException) as err:
            await ex.escalate_dependency(db,g.id,oid,data,actor)
        assert err.value.status_code==(403 if mode=='unauthorized' else 409)
        assert g.version==3
        db.add_all.assert_not_called()

@pytest.mark.asyncio
@pytest.mark.parametrize("available,capacity,workload",[(False,5,0),(True,1,1)])
async def test_designation_enforces_capacity(setup,available,capacity,workload):
    db,g,c,d,s,actor=setup
    uid=uuid4()
    assignment=NS(id=uuid4(),assignee_user_id=None,version=1)
    db.scalar.side_effect=[assignment,NS(id=uid,is_active=True,is_service_account=False,email="user@staff.local.org"),uid,NS(is_available=available,max_active_workload=capacity),workload]
    db.execute=AsyncMock(return_value=NS(all=lambda:[('execution:write',d)]))
    with pytest.raises(HTTPException) as err:
        await ex.designate(db,g.id,NS(version=3,assignee_user_id=uid,reason='Synthetic assignment'),actor)
    assert err.value.status_code==409
    assert assignment.assignee_user_id is None and g.version==3

@pytest.mark.asyncio
@pytest.mark.parametrize('designated,accepted',[(False,False),(True,False),(True,True)])
async def test_acknowledged_assignment_gate(setup,designated,accepted):
    db,g,c,d,s,actor=setup
    assignment=NS(assignee_user_id=actor.user_id if designated else None,accepted_at='now' if accepted else None)
    db.scalar.return_value=assignment
    if designated and accepted:
        assert await ex.acknowledged_assignment(db,g.id,d) is assignment
    else:
        with pytest.raises(HTTPException) as err:
            await ex.acknowledged_assignment(db,g.id,d)
        assert err.value.status_code==409

def test_current_support_requires_current_completion():
    dep=uuid4();route=NS(confirmation_status='confirmed',department_id=dep)
    assert ex.unfinished_support([route],[])
    assert not ex.unfinished_support([route],[NS(department_id=dep,status='completed')])
    route.confirmation_status='suggested'
    assert ex.unfinished_support([route],[NS(department_id=dep,status='completed')])
