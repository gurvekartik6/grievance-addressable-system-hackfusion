from contextlib import asynccontextmanager
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.app.services import workflow_resume as service


def test_checkpoint_connection_options_are_conninfo_encoded():
    from psycopg.conninfo import conninfo_to_dict
    from sqlalchemy.engine import make_url

    conn = service._checkpoint_connection_string(
        make_url("postgresql://db-pooler.example/test"),
        "disable",
    )
    params = conninfo_to_dict(conn)

    assert params["host"] == "db.example"
    assert params["sslmode"] == "disable"
    assert params["connect_timeout"] == "10"
    assert params["options"] == "-c statement_timeout=15000 -c lock_timeout=5000"


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario,code", [("allowed",None),("no_permission",403),("wrong_department",403),("sensitive",403),("stale",409),("policy",409),("assigned",403)])
async def test_resume_guards(monkeypatch,scenario,code):
    dept, user, case, review, policy = [uuid4() for _ in range(5)]
    g=NS(id=case,status="human_review",version=2,is_sensitive=scenario=="sensitive",identity_hidden=False)
    c=NS(id=uuid4(),sensitive=False,identity_hiding=False)
    p=NS(id=policy,version=1,rules={})
    r=NS(id=review,subject_id=case,status="pending",assigned_reviewer_id=uuid4() if scenario=="assigned" else None,evidence_snapshot={"grievance_version":2,"policy_id":str(policy),"policy_version":0 if scenario=="policy" else 1,"department_id":str(dept)})
    actor=NS(user_id=user,allows=lambda permission,d: permission=="review:decide" and d==dept and scenario not in ("no_permission","wrong_department"))
    @asynccontextmanager
    async def begin():
        yield
    db=NS(begin=begin,scalar=AsyncMock(return_value=r))
    monkeypatch.setattr(service.governance,"context",AsyncMock(return_value=(g,c,dept)))
    monkeypatch.setattr(service.governance,"active_policy",AsyncMock(return_value=p))
    monkeypatch.setattr(service,"evaluate",lambda *args:{})
    operation=Mock(return_value={"execution_authorized":False})
    monkeypatch.setattr(service,"checkpoint_operation",operation)
    if code:
        with pytest.raises(HTTPException) as err:
            await service.operate(db,review,1 if scenario=="stale" else 2,actor,True)
        assert err.value.status_code==code
        operation.assert_not_called()
    else:
        assert await service.operate(db,review,2,actor,True)=={"execution_authorized":False}
        operation.assert_called_once()
        assert operation.call_args.args[0].startswith("review-v1-")
        assert g.status=="human_review" and r.status=="pending"
