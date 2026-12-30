from types import SimpleNamespace
from backend.app.agents.orchestration import decision_receipt


def test_receipt_excludes_private_checkpoint_fields():
    run = SimpleNamespace(checkpoint={'outcome': 'human_review_required', 'policy_version': 2,
                                      'description': 'private', 'trace_reference': 'private',
                                      'execution_authorized': True}, completed_at=None, status='completed')
    receipt = decision_receipt(run, False)
    assert receipt == {'outcome': 'human_review_required', 'policy_version': 2,
                       'execution_authorized': False, 'completed_at': None,
                       'status': 'completed', 'evidence_status': 'historical_only'}
    assert decision_receipt(run, True) is None


def test_receipt_never_invents_outcome():
    assert decision_receipt(None, False) is None
    run = SimpleNamespace(checkpoint={'outcome': 'auto_closed'}, completed_at=None, status='completed')
    assert decision_receipt(run, False) is None
