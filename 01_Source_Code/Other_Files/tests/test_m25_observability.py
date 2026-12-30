import json
import logging
import pytest
from backend.app.agents.tracing import trace_step
from backend.app.agents.local_intelligence import advisory_sentiment


def test_stage_logs_are_safe_on_failure(monkeypatch, caplog):
    monkeypatch.delenv('LANGFUSE_ENABLED', raising=False)
    with caplog.at_level(logging.INFO, logger='jansahayak.agents'):
        with pytest.raises(RuntimeError):
            with trace_step('risk') as traced:
                assert not traced
                raise RuntimeError('private complaint text')
    records = [json.loads(r.message) for r in caplog.records if r.name == 'jansahayak.agents']
    assert [r['event'] for r in records] == ['agent_stage_started', 'agent_stage_finished']
    assert records[-1]['outcome'] == 'failed'
    assert records[-1]['duration_ms'] >= 0
    assert 'private complaint text' not in repr(records)


@pytest.mark.parametrize('language,phrase', [('en','frustrated'),('hi','निराश'),('mr','त्रस्त'),('gu','નિરાશ'),('te','నిరాశ')])
def test_advisory_sentiment(language,phrase):
    assert advisory_sentiment(phrase,language)['label'] == 'negative_signal'
    assert advisory_sentiment(phrase,language,protected=True)['label'] is None


def test_sentiment_abstains():
    assert advisory_sentiment('road issue','en')['label'] is None
    assert advisory_sentiment('frustrated','xx')['label'] is None
