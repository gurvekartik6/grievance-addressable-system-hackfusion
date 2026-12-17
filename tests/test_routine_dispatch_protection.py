"""Protected cases never enter autonomous inspection or synthetic fulfillment."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from backend.app.services import routine_dispatch, governance

@pytest.mark.asyncio
@pytest.mark.parametrize("flag", ["is_sensitive", "identity_hidden", "source_grievance_id"])
async def test_dispatch_stops_before_identity_or_execution_lookup(monkeypatch, flag):
    monkeypatch.setattr(routine_dispatch.settings, 'isolated_demo_mode', True)
    g = SimpleNamespace(status='assigned', version=4, is_sensitive=False,
                        identity_hidden=False, source_grievance_id=None)
    setattr(g, flag, True)
    c = SimpleNamespace(sensitive=False, identity_hiding=False)
    monkeypatch.setattr(governance, 'context', AsyncMock(return_value=(g, c, None)))
    db = SimpleNamespace(get=AsyncMock())
    event = SimpleNamespace(aggregate_id=None, payload={'version': 4})
    await routine_dispatch.dispatch(db, event)
    db.get.assert_not_awaited()
