from uuid import uuid4
from unittest.mock import AsyncMock
from fastapi import HTTPException
import pytest
from backend.app.core.auth import Principal
from backend.app.services.field_access import field_only,require_assigned,require_supervisor

@pytest.mark.asyncio
async def test_field_scope_is_enforced_without_relaxing_legacy_staff():
    department=uuid4()
    field=Principal(frozenset({('execution:write',department),('field:assigned_only',department)}),uuid4())
    supervisor=Principal(frozenset({('execution:write',department),('department:supervise',department)}),uuid4())
    db=AsyncMock()
    db.scalar.return_value=None
    assert field_only(field) and not field_only(supervisor)
    with pytest.raises(HTTPException) as err:
        require_supervisor(field)
    assert err.value.status_code==403
    with pytest.raises(HTTPException) as err:
        await require_assigned(db,field,uuid4())
    assert err.value.status_code==404
    db.scalar.return_value=uuid4()
    await require_assigned(db,field,uuid4())
    db.scalar.reset_mock()
    require_supervisor(supervisor)
    await require_assigned(db,supervisor,uuid4())
    db.scalar.assert_not_awaited()
