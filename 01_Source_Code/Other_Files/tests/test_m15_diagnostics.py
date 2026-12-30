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
    monkeypatch.setattr(provider_diagnostic,'create_trace',lambda tid:('submitted',tid))
    monkeypatch.setattr(provider_diagnostic,'trace_visible',lambda tid:True)
    assert await provider_diagnostic.check_trace('a'*32)==('verified','a'*32)
    monkeypatch.setattr(provider_diagnostic,'trace_visible',lambda tid:False)
    monkeypatch.setattr(provider_diagnostic.asyncio,'sleep',AsyncMock())
    assert await provider_diagnostic.check_trace('a'*32)==('submitted_unconfirmed','a'*32)

@pytest.mark.asyncio
async def test_diagnostic_is_opt_in(monkeypatch):
    monkeypatch.setattr(provider_diagnostic.settings,'environment','testing')
    await provider_diagnostic.run_once('m15-test')


def test_provider_http_diagnostics_do_not_expose_response(monkeypatch):
    import urllib.error
    from backend.app.agents import gemini
    def fail(*args,**kwargs):
        raise urllib.error.HTTPError('https://example.invalid/private',503,'private response',{},None)
    # Mock the opener used by the no-redirect adapter. Patching urlopen alone
    # leaves the real transport reachable during unit tests.
    fake_opener=Mock()
    fake_opener.open.side_effect=fail
    monkeypatch.setattr(gemini.urllib.request,'build_opener',lambda *handlers:fake_opener)
    monkeypatch.setattr(gemini.time,'sleep',lambda *args:None)
    with pytest.raises(GeminiFailure) as exc:
        gemini.Gemini(key='synthetic-key').classify('Synthetic road issue',{'C001':'Road'})
    assert fake_opener.open.call_count==2
    assert exc.value.diagnostics()=={'phase':'classification','http_status':503}
    assert 'private' not in str(exc.value)
