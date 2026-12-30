import pytest
from backend.app.agents.assistance import rank_categories,next_citizen_step,plan_steps
def test_multilingual_ranking():
    assert rank_categories('रस्त्यावर खड्डा आहे',{'C001','C009'})==['C001']
    assert rank_categories('सड़क पर गड्ढा',{'C001'})==['C001']
    assert rank_categories('streetlight and exposed wire',{'C009','C010'})==['C010']
    assert rank_categories('unknown issue',{'C001'})==[]
def test_intake_prompts():
    assert next_citizen_step('','',False)=='Describe the issue in your own words.'
    assert next_citizen_step('Pothole','',False)=='Where did the issue occur?'
    assert next_citizen_step('Pothole','Demo',False)=='Choose or confirm the suggested category.'
def test_plan_gates():
    assert plan_steps('assignment_pending',False,False,0,0,False)==['Confirm approved assignment']
    assert plan_steps('assigned',True,False,0,0,False)==['Obtain officer acknowledgement']
    assert 'Complete departmental support' in plan_steps('in_progress',True,True,1,1,True)
    assert plan_steps('closed',True,True,2,2,False)==[]

def test_regional_and_complete_category_ranking():
    assert rank_categories('રસ્તા પર ખાડા',{'C001'})==['C001']
    assert rank_categories('నీరు రావడం లేదు',{'C004'})==['C004']
    assert rank_categories('confidential medical and pothole',{'C030','C001'})==['C030']
    assert rank_categories('flooding',{'C027'})==['C027']


def test_protection_questionnaire_negative_and_real_risk():
    from backend.app.agents.assistance import protected_description
    assert not protected_description('Water supply interrupted.\nIs anyone in immediate danger? No')
    assert protected_description('Water supply interrupted.\nIs anyone in immediate danger? Yes')
    assert protected_description('Water supply interrupted.\nIs anyone in immediate danger? No\nDomestic violence reported.')
    for description in ('घरेलू हिंसा', 'कौटुंबिक हिंसा', 'ઘરેલુ હિંસા', 'గృహ హింస'):
        assert protected_description(description + '\nIs anyone in immediate danger? No')



@pytest.mark.asyncio
async def test_gemini_category_hint_requires_explicit_consent_and_skips_protected(monkeypatch):
    from types import SimpleNamespace
    from backend.app.agents.assistance import gemini_category_hint
    calls=[]
    class FakeGemini:
        model='gemini-test-model'
        def classify(self,description,categories):
            calls.append((description,categories))
            return SimpleNamespace(category_id='C001')
    monkeypatch.setattr('backend.app.agents.gemini.Gemini',FakeGemini)
    candidates=[{'id':'C001','name':'Roads','protected':False}]
    assert await gemini_category_hint('Road damage',candidates,consent=False,protected=False) is None
    assert await gemini_category_hint('Road damage',candidates,consent=True,protected=True) is None
    assert calls==[]
    result=await gemini_category_hint('Road damage',candidates,consent=True,protected=False)
    assert result=={'category_id':'C001','category_name':'Roads','model':'gemini-test-model'}
    assert len(calls)==1


@pytest.mark.asyncio
async def test_gemini_category_hint_falls_back_when_provider_fails(monkeypatch):
    from backend.app.agents.assistance import gemini_category_hint
    class FailedGemini:
        model='gemini-test-model'
        def classify(self,*args):
            raise RuntimeError('provider unavailable')
    monkeypatch.setattr('backend.app.agents.gemini.Gemini',FailedGemini)
    result=await gemini_category_hint('Road damage',[{'id':'C001','name':'Roads','protected':False}],consent=True,protected=False)
    assert result is None
