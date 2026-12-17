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
        yield SimpleNamespace(update=lambda **kw:calls.append(kw))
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
