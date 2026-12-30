import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import pytest
from fastapi import HTTPException
from backend.app.api.v1.endpoints import intelligence
from scripts.data_validation.loader import load_all_datasets


def test_matching_source_only_for_exact_nonprotected_dataset_text():
    datasets=load_all_datasets()
    row=intelligence.eligible_rows(datasets)[0]
    g=NS(description=row['complaint_text'],is_sensitive=False,identity_hidden=False)
    c=NS(source_category_id=row['category_id'],sensitive=False,identity_hiding=False)
    assert intelligence.matching_source(g,c,datasets)
    g.description+=' altered'
    assert intelligence.matching_source(g,c,datasets) is None
    g.description=row['complaint_text']
    g.is_sensitive=True
    assert intelligence.matching_source(g,c,datasets) is None


def test_consent_and_source_checked_before_provider(monkeypatch):
    provider=Mock()
    monkeypatch.setattr(intelligence,'Gemini',provider)
    datasets=load_all_datasets()
    source=intelligence.eligible_rows(datasets)[0]['grievance_id']
    for invalid,consent in ((source,False),('unapproved',True)):
        with pytest.raises(HTTPException):
            asyncio.run(intelligence.provider_demo(None,datasets,invalid,consent))
    provider.assert_not_called()


def test_authorized_demo_calls_existing_pipeline(monkeypatch):
    datasets=load_all_datasets()
    source=intelligence.eligible_rows(datasets)[0]['grievance_id']
    provider=Mock()
    pipeline=AsyncMock(return_value={'execution_authorized':False})
    monkeypatch.setattr(intelligence,'Gemini',lambda:provider)
    monkeypatch.setattr(intelligence,'run_synthetic',pipeline)
    monkeypatch.setattr(intelligence,'_last_started',float('-inf'))
    assert asyncio.run(intelligence.provider_demo(None,datasets,source,True))=={'execution_authorized':False}
    pipeline.assert_awaited_once_with(None,provider,datasets,source,external_processing_allowed=True)


def test_demo_access_requires_staff():
    from backend.app.core.auth import Principal
    from uuid import uuid4
    with pytest.raises(HTTPException):
        intelligence.require_demo_access(Principal(frozenset({('citizen:self',None)}),uuid4()))
    intelligence.require_demo_access(Principal(frozenset({('review:decide',uuid4())}),uuid4()))


def test_provider_failure_is_safe_and_never_matches_itself(monkeypatch):
    from backend.app.agents.gemini import GeminiFailure
    from backend.app.services import worker_health
    datasets=load_all_datasets()
    source=intelligence.eligible_rows(datasets)[0]['grievance_id']
    monkeypatch.setattr(intelligence,'Gemini',lambda:Mock())
    monkeypatch.setattr(intelligence,'run_synthetic',AsyncMock(side_effect=GeminiFailure('quota_exceeded')))
    monkeypatch.setattr(intelligence,'_last_started',float('-inf'))
    observe=AsyncMock()
    monkeypatch.setattr(worker_health,'record_provider_observation',observe)
    result=asyncio.run(intelligence.provider_demo(None,datasets,source,True))
    assert result['provider_status']=='local_fallback'
    assert result['provider_error_code']=='quota_exceeded' and result['execution_authorized'] is False
    assert source not in result['semantic']['duplicate_candidates']
    assert all(r['source_reference']!=source for r in result['semantic']['lexical_evidence'])
    observe.assert_awaited_once_with(False,'quota_exceeded')
    assert GeminiFailure('arbitrary secret').code=='assessment_failed'



def test_coordination_analysis_returns_no_department_when_no_distinct_action():
    from backend.app.agents.gemini import Gemini
    response={'candidates':[{'content':{'parts':[{'text':'{"coordination_needed":false,"recommended_department_id":"none","reason":"The sanitation team can clear the blocked drain independently.","required_action":"No separate supporting task is necessary."}'}]}}]}
    provider=Gemini(key='test-key',transport=lambda model,method,payload:response)
    result=provider.analyze_coordination('A blocked roadside drain.', 'Public Sanitation', [
        {'id':'water-id','name':'Water Supply'}
    ])
    assert result['coordination_needed'] is False
    assert result['recommended_department_id']=='none'


def test_coordination_analysis_only_accepts_supplied_supporting_department():
    from backend.app.agents.gemini import Gemini, GeminiFailure
    response={'candidates':[{'content':{'parts':[{'text':'{"coordination_needed":true,"recommended_department_id":"water-id","reason":"Drainage overflow is beside a drinking-water pipeline.","required_action":"Inspect the pipeline and test water quality."}'}]}}]}
    provider=Gemini(key='test-key',transport=lambda model,method,payload:response)
    result=provider.analyze_coordination('Drainage overflow near a water pipeline.', 'Public Sanitation', [
        {'id':'water-id','name':'Water Supply'}
    ])
    assert result['coordination_needed'] is True
    assert result['recommended_department_id']=='water-id'
    invalid={'candidates':[{'content':{'parts':[{'text':'{"coordination_needed":true,"recommended_department_id":"unknown","reason":"Reason","required_action":"Action"}'}]}}]}
    provider=Gemini(key='test-key',transport=lambda model,method,payload:invalid)
    with pytest.raises(GeminiFailure):
        provider.analyze_coordination('Complaint.', 'Public Sanitation', [{'id':'water-id','name':'Water Supply'}])



def test_gemini_generation_uses_reasonable_timeout_and_logs_success(monkeypatch, caplog):
    import json
    from backend.app.agents.gemini import Gemini
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self,limit): return json.dumps({'candidates':[]}).encode()
    class Opener:
        def open(self,request,timeout):
            assert timeout == 30
            return Response()
    monkeypatch.setattr('urllib.request.build_opener',lambda *args:Opener())
    with caplog.at_level('INFO',logger='jansahayak.gemini'):
        result=Gemini(key='test-key')._request_untraced('gemini-3.5-flash-lite','generateContent',{})
    assert result=={'candidates':[]}
    assert 'gemini_request_succeeded' in caplog.text


def test_gemini_http_failure_logs_safe_status_without_response_body(monkeypatch, caplog):
    import urllib.error
    from backend.app.agents.gemini import Gemini, GeminiFailure
    class Opener:
        def open(self,request,timeout):
            raise urllib.error.HTTPError(request.full_url,429,'quota',{},None)
    monkeypatch.setattr('urllib.request.build_opener',lambda *args:Opener())
    with caplog.at_level('ERROR',logger='jansahayak.gemini'):
        with pytest.raises(GeminiFailure) as error:
            Gemini(key='test-key')._request_untraced('gemini-3.5-flash-lite','generateContent',{})
    assert error.value.code=='quota_exceeded'
    assert error.value.http_status==429
    assert 'quota_exceeded' in caplog.text
    assert 'test-key' not in caplog.text



@pytest.mark.parametrize(('complaint','reason','action'),[
    ('पानी की आपूर्ति बंद है।','पानी की आपूर्ति की जाँच करें।','पाइपलाइन और जल आपूर्ति की जाँच करें।'),
    ('पाणीपुरवठा बंद आहे.','पाणीपुरवठा तपासण्याची गरज आहे.','जलवाहिनी आणि पाणीपुरवठा तपासा.'),
])
def test_coordination_prompt_preserves_hindi_and_marathi_language(complaint,reason,action):
    from backend.app.agents.gemini import Gemini
    import json
    captured={}
    response={'candidates':[{'content':{'parts':[{'text':json.dumps({
        'coordination_needed':True,'recommended_department_id':'water-id',
        'reason':reason,'required_action':action},ensure_ascii=False)}]}}]}
    def transport(model,method,payload):
        captured.update(payload)
        return response
    result=Gemini(key='test-key',transport=transport).analyze_coordination(
        complaint,'Public Sanitation',[{'id':'water-id','name':'Water Supply'}])
    instructions=captured['systemInstruction']['parts'][0]['text']
    assert 'Marathi' in instructions and 'Hindi' in instructions
    assert 'same language as the complaint' in instructions
    assert result['reason']==reason and result['required_action']==action
