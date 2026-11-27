from datetime import datetime, timezone, timedelta
from backend.app.agents.orchestration import risk,verify_refs
from backend.app.agents.tracing import trace_step
from scripts.data_validation.loader import load_all_datasets
import hashlib,json,pytest

def test_risk():
    now=datetime.now(timezone.utc)
    assert risk(None,now)=='unknown'
    assert risk(now,now)=='overdue'
    assert risk(now+timedelta(hours=1),now)=='due_soon'
    assert risk(now+timedelta(days=2),now)=='within_sla'

def test_verify_refs():
    rows=load_all_datasets()['mock_grievance_history.csv']
    r=next(r for r in rows if r['sensitive']==r['identity_hiding']=='FALSE')
    ref={'source_reference':r['grievance_id'],'content_hash':hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()}
    assert verify_refs([ref],rows,r['category_id'])==[ref]
    assert verify_refs([{**ref,'content_hash':'bad'}],rows,r['category_id'])==[]

def test_trace_disabled(monkeypatch):
    monkeypatch.delenv('LANGFUSE_ENABLED',raising=False)
    with trace_step('risk'): pass
    with pytest.raises(ValueError):
        with trace_step('raw text'): pass
