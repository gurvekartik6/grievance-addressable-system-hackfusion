import pytest
from unittest.mock import AsyncMock,Mock
from backend.app.agents import orchestration
from backend.app.agents.gemini import GeminiFailure
from backend.app.services import provider_diagnostic
from scripts.data_validation.loader import load_all_datasets

@pytest.mark.asyncio
async def test_index_missing_stops_embedding_request():
    data=load_all_datasets()
    source=next(r for r in data['mock_grievance_history.csv'] if r['sensitive']==r['identity_hiding']=='FALSE')['grievance_id']
    db=AsyncMock()
    db.scalar.return_value=0
    gemini=Mock(embedding_model='unindexed-model')
    with pytest.raises(GeminiFailure) as exc:
        await orchestration.semantic_demo(db,gemini,source,data)
    assert exc.value.code=='embedding_index_missing'
    gemini.embed.assert_not_called()

@pytest.mark.asyncio
async def test_trace_requires_readback(monkeypatch):
    monkeypatch.setattr(provider_diagnostic,'create_trace',lambda tid:'submitted')
    monkeypatch.setattr(provider_diagnostic,'trace_visible',lambda tid:True)
    assert await provider_diagnostic.check_trace('a'*32)=='verified'
    monkeypatch.setattr(provider_diagnostic,'trace_visible',lambda tid:False)
    monkeypatch.setattr(provider_diagnostic.asyncio,'sleep',AsyncMock())
    assert await provider_diagnostic.check_trace('a'*32)=='submitted_unconfirmed'

@pytest.mark.asyncio
async def test_diagnostic_is_opt_in(monkeypatch):
    monkeypatch.setattr(provider_diagnostic.settings,'environment','testing')
    await provider_diagnostic.run_once('m15-test')
