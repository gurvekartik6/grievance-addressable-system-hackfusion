import asyncio
from unittest.mock import AsyncMock, Mock
import pytest
from backend.app.agents.pipeline import run_synthetic
from backend.app.agents import pipeline
from scripts.data_validation.loader import load_all_datasets

@pytest.mark.parametrize('consent,source', [(False,'GRV-00001'), (True,'missing')])
def test_pipeline_rejects_before_provider(consent,source):
    provider=Mock()
    with pytest.raises(ValueError):
        asyncio.run(run_synthetic(None,provider,load_all_datasets(),source,external_processing_allowed=consent))
    assert not provider.mock_calls

def test_pipeline_combines_without_authorizing(monkeypatch):
    datasets=load_all_datasets()
    row=next(r for r in datasets['mock_grievance_history.csv'] if r['sensitive']==r['identity_hiding']=='FALSE')
    classify=Mock(return_value={'draft':{'category_id':row['category_id']}})
    semantic=AsyncMock(return_value={'evidence':[]})
    monkeypatch.setattr(pipeline,'assess_demo',classify)
    monkeypatch.setattr(pipeline,'semantic_demo',semantic)
    db=Mock(begin_nested=Mock(return_value=AsyncMock()))
    result=asyncio.run(run_synthetic(db,Mock(),datasets,row['grievance_id'],external_processing_allowed=True))
    assert result['category_agreement'] and not result['execution_authorized']
    assert result['outcome']=='human_review_required'
    db.begin_nested.assert_called_once()
    semantic.assert_awaited_once()
