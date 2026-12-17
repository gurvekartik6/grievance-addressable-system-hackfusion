"""Focused regression coverage for bounded recovery and privacy."""
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
import pytest
from backend.app.agents.active_history import historical_duration
from backend.app.services.live_communication import eligible
from backend.app.services.demo_agents import protected

@pytest.mark.asyncio
async def test_missing_category_does_not_scan_all_history():
    db=NS(scalars=AsyncMock())
    assert await historical_duration(db,None)==(None,0)
    db.scalars.assert_not_awaited()

def test_independent_protection_signal_blocks_external_and_mock_delivery():
    g=NS(is_sensitive=False,identity_hidden=False,description='exposed wire')
    c=NS(sensitive=False,identity_hiding=False)
    assert protected(g,c)
    assert not eligible(g,c)
    g.description='no water'
    assert not protected(g,c)
    assert eligible(g,c)
