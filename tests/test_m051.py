import json
import pytest
from backend.app.agents.gemini import Gemini, GeminiFailure
from backend.app.agents.intelligence import assess_demo
from scripts.data_validation.loader import load_all_datasets

def transport(model, method, payload):
    if method=='embedContent': return {'embedding':{'values':[1.0]*768}}
    return {'candidates':[{'content':{'parts':[{'text':json.dumps(dict(category_id='C021',language='mr',description='Bus shelter damaged',locality=''))}]}}]}

def test_proposal():
    g=Gemini(transport=transport)
    assert g.classify('बस थांबा', {'C021':'Bus'}).language=='mr'
    with pytest.raises(GeminiFailure) as err: g.classify('test', {'C001':'Road'})
    assert err.value.code == 'invalid_response' and err.value.phase == 'classification'

def test_vector():
    assert len(Gemini(transport=transport).embed('bus'))==768
    with pytest.raises(ValueError): Gemini(transport=lambda *a:{'embedding':{'values':[1]}}).embed('bus')

def test_privacy():
    with pytest.raises(ValueError): assess_demo('private citizen data',load_all_datasets(),Gemini(transport=transport),external_processing_allowed=True)

def test_demo():
    d=load_all_datasets(); row=next(r for r in d['mock_grievance_history.csv'] if r['grievance_id']=='GRV-00001')
    result=assess_demo(row['complaint_text'],d,Gemini(transport=transport),external_processing_allowed=True)
    assert result['outcome']=='human_review_required' and result['missing_fields']==['locality'] and result['verification']=='unverified'
