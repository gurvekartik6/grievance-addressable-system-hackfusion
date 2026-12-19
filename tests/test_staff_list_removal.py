from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.app.api.v1.endpoints import enrollment


def database(scalars, roles=()):
    db = MagicMock()
    db.scalar = AsyncMock(side_effect=scalars)
    result = MagicMock()
    result.all.return_value = list(roles)
    db.scalars = AsyncMock(return_value=result)
    db.begin.return_value.__aenter__ = AsyncMock()
    db.begin.return_value.__aexit__ = AsyncMock(return_value=False)
    return db


def actor(admin=True):
    return SimpleNamespace(user_id=uuid4(), allows=lambda permission: admin)


@pytest.mark.asyncio
async def test_only_revoked_or_expired_invitations_can_be_removed(monkeypatch):
    monkeypatch.setattr(enrollment, 'enrollment_lock', AsyncMock())
    invite_id = uuid4()
    for status, expires, allowed in [
        ('revoked', datetime.now(timezone.utc) + timedelta(hours=1), True),
        ('pending', datetime.now(timezone.utc) - timedelta(hours=1), True),
        ('pending', datetime.now(timezone.utc) + timedelta(hours=1), False),
        ('completed', datetime.now(timezone.utc) - timedelta(hours=1), False),
    ]:
        invite = SimpleNamespace(id=invite_id, status=status, expires_at=expires)
        db = database([invite, None])
        if allowed:
            assert (await enrollment.remove_invitation_history(invite_id, actor(), db))['status'] == 'removed'
            assert db.add.call_args.args[0].action == 'identity.staff_invitation_hidden'
        else:
            with pytest.raises(HTTPException) as error:
                await enrollment.remove_invitation_history(invite_id, actor(), db)
            assert error.value.status_code == 409
            db.add.assert_not_called()


@pytest.mark.asyncio
async def test_staff_removal_requires_inactive_non_admin_account(monkeypatch):
    monkeypatch.setattr(enrollment, 'enrollment_lock', AsyncMock())
    user_id = uuid4()
    for active, roles, allowed in [(False, ['staff_officer'], True),
                                    (True, ['staff_officer'], False),
                                    (False, ['demo_admin'], False)]:
        db = database([SimpleNamespace(is_active=active), None, None], roles)
        if allowed:
            assert (await enrollment.remove_inactive_staff(user_id, actor(), db))['status'] == 'removed'
            assert db.add.call_args.args[0].action == 'identity.inactive_staff_hidden'
        else:
            with pytest.raises(HTTPException) as error:
                await enrollment.remove_inactive_staff(user_id, actor(), db)
            assert error.value.status_code == 409
            db.add.assert_not_called()


@pytest.mark.asyncio
async def test_removal_requires_administrator():
    db = database([])
    with pytest.raises(HTTPException) as error:
        await enrollment.remove_invitation_history(uuid4(), actor(False), db)
    assert error.value.status_code == 403
    db.begin.assert_not_called()
