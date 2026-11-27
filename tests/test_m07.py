from datetime import datetime, timezone, timedelta
import pytest
from backend.app.agents.civic import report, simulate, sla_signal
from backend.app.api.v1.endpoints.civic import authorize
from backend.app.core.auth import Principal
from fastapi import HTTPException
from scripts.data_validation.loader import load_all_datasets

def test_real_dataset_aggregate():
    rows=load_all_datasets()['mock_grievance_history.csv']
    result=report(rows)
    assert result['hotspots'] and result['forecast_status']=='unavailable'
    assert all(c['count']>=5 for c in result['hotspots'])
    assert 'complaint_text' not in str(result)
    assert all(e['origin']=='imported_source' for e in result['graph'])

def test_protected_and_small_groups():
    rows=load_all_datasets()['mock_grievance_history.csv']
    assert report([dict(r,sensitive='TRUE') for r in rows])['hotspots']==[]
    assert report(rows[:1])['hotspots']==[]

def test_scenario():
    a=simulate(20,2,5,5,2,'2025-01-01')
    assert a['queue_clear_days']==4 and a['hash']==simulate(20,2,5,5,2,'2025-01-01')['hash']
    assert simulate(20,1,5,5,2,'x')['queue_clear_days'] is None
    with pytest.raises(ValueError): simulate(20,0,5,5,2,'x')

def test_sla():
    now=datetime.now(timezone.utc)
    assert sla_signal(now+timedelta(hours=2),now,3)=='scenario_at_risk'
    assert sla_signal(None,now,3)=='unknown'

def test_admin_gate():
    with pytest.raises(HTTPException): authorize(Principal(frozenset()))
