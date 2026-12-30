import json
import logging
import sys
from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from backend.app.agents.tracing import trace_step

@pytest.mark.parametrize('failure',[False, True])
def test_trace_safe_provider_metadata(monkeypatch,caplog,failure):
    calls=[]
    @contextmanager
    def span(**kwargs):
        calls.append(kwargs)
        yield SimpleNamespace(trace_id='a'*32,update=lambda **kw:calls.append(kw))
    monkeypatch.setenv('LANGFUSE_ENABLED','1')
    monkeypatch.setitem(sys.modules,'langfuse',SimpleNamespace(get_client=lambda:SimpleNamespace(start_as_current_observation=span)))
    with caplog.at_level(logging.INFO,logger='jansahayak.agents'):
        if failure:
            with pytest.raises(RuntimeError):
                with trace_step('inspection_dispatch') as traced:
                    assert traced
                    raise RuntimeError('private test payload')
        else:
            with trace_step('assignment_selection') as traced:
                assert traced
    assert calls[1]['output']['outcome']==('failed' if failure else 'completed')
    assert calls[1]['level']==('ERROR' if failure else 'DEFAULT')
    assert calls[1]['output']['duration_ms']>=0
    assert 'private test payload' not in repr(calls)
    assert 'private test payload' not in caplog.text

def test_invalid_stage():
    with pytest.raises(ValueError):
        with trace_step('not_allowed'):pass


def test_trace_metadata_allows_only_verified_shape_and_never_protected_ids():
    from backend.app.agents.tracing import decision_metadata
    data = {
        'outcome': 'human_review_required', 'protected': False,
        'policy_signal': {'confidence_heuristic': 0.9, 'private': 'name'},
        'evidence': [{'source_id': 'GRV-00123', 'text': 'private'}, {'source_id': 'personal'}],
    }
    assert decision_metadata(data) == {
        'decision': 'human_review_required', 'routing_heuristic': 0.9,
        'synthetic_references': ['GRV-00123'],
    }
    assert 'synthetic_references' not in decision_metadata({**data, 'protected': True})
    assert not decision_metadata({**data, 'outcome': 'personal'})


@pytest.mark.parametrize('fallback', [True, False])
def test_provider_log_drops_text_and_reports_fallback(fallback):
    from datetime import UTC, datetime
    from backend.app.services.action_audit import provider_audit
    result = {'provider_status': 'local_fallback' if fallback else 'completed',
              'classification': {'description': 'never copy this'}}
    audit = provider_audit('GRV-00001', result, datetime.now(UTC))
    assert audit.actor_type == 'AI_SYSTEM' and audit.run.model_name
    assert audit.run.output_summary['execution_authorized'] is False
    assert audit.run.status == ('failed' if fallback else 'completed')
    assert 'never copy this' not in str(audit.run.output_summary)
