from unittest.mock import Mock
from backend.app.agents.gemini import GeminiFailure, Proposal
from backend.app.agents.provider_router import ProviderRouter

def test_failover(monkeypatch):
    monkeypatch.setenv('AI_PROVIDER_ORDER','groq,gemini,openrouter')
    router=ProviderRouter(Mock())
    expected=Proposal(category_id='C003',language='mr',description='Pipe leak',locality='')
    classify=Mock(side_effect=[GeminiFailure('invalid_response'),expected])
    monkeypatch.setattr(router,'_classify',classify)
    assert router.classify('पाणी गळती',{'C003':'Pipeline leakage'})==expected
    assert router.last_provider=='gemini'
    assert router.failures==[{'provider':'groq','code':'invalid_response'}]
