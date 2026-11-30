from datetime import date,timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,MagicMock
from uuid import uuid4,uuid5,NAMESPACE_URL
import pytest
from fastapi import HTTPException
from backend.app.agents.civic import report
from backend.app.api.v1.endpoints import civic

def rows():
    result=[]
    for week,count in enumerate([1,1,1,1,1,8,1]):
        for i in range(count):
            result.append(dict(grievance_id=f'{week}-{i}',data_origin='SYNTHETIC_DEMO',sensitive='FALSE',identity_hiding='FALSE',broad_location_taluka='Synthetic area',category_id='category',department_id='department',status='Closed',submission_date=(date(2025,1,6)+timedelta(weeks=week)).strftime('%d-%m-%Y')))
    return result

def test_graph_and_anomaly():
    data=rows()
    r=report(data)
    assert len(r['graph'])==2
    assert r['root_cause_candidates'][0]['causal_claim'] is False
    assert len(r['anomaly_candidates'])==1
    assert r['anomaly_candidates'][0]['count']==8
    assert r['anomaly_candidates'][0]['baseline_median']==1
    assert r['forecast_status']==r['budget_status']=='unavailable'
    assert report(list(reversed(data)))==r

@pytest.mark.parametrize('flag,value',[('sensitive','TRUE'),('identity_hiding','TRUE'),('data_origin','REAL')])
def test_protected_records_excluded(flag,value):
    data=rows()
    assert report(data+[dict(r,**{flag:value}) for r in data])==report(data)

def test_small_group_suppression():
    r=report(rows()[:4])
    assert not r['graph'] and not r['root_cause_candidates'] and not r['anomaly_candidates']

@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['success','duplicate','invalid','forbidden'])
async def test_review(mode,monkeypatch):
    monkeypatch.setattr(civic,'load_all_datasets',lambda:{'mock_grievance_history.csv':rows()})
    finding=report(rows())['anomaly_candidates'][0]
    actor=NS(user_id=uuid4(),allows=lambda *args:mode!='forbidden')
    db=MagicMock()
    db.begin.return_value.__aenter__=AsyncMock()
    db.begin.return_value.__aexit__=AsyncMock(return_value=False)
    db.execute=AsyncMock()
    db.scalar=AsyncMock(return_value=uuid4() if mode=='duplicate' else None)
    body=civic.FindingDecision(kind='anomaly_candidates',evidence_hash='0'*64 if mode=='invalid' else finding['evidence_hash'],decision='investigate',reason='Synthetic review')
    if mode=='success':
        result=await civic.review_finding(body,actor,db)
        assert result['execution_authorized'] is False
        log=db.add.call_args.args[0]
        db.scalars=AsyncMock(return_value=NS(all=lambda:[log]))
        result=await civic.analytics(actor,db)
        assert result['anomaly_candidates'][0]['human_status']=='investigate'
    else:
        with pytest.raises(HTTPException) as err:
            await civic.review_finding(body,actor,db)
        assert err.value.status_code=={'duplicate':409,'invalid':422,'forbidden':403}[mode]
        db.add.assert_not_called()
