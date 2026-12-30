"""Source-level regression contracts; execute in M43, not against production."""
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from fastapi import HTTPException
from backend.app.api.v1.endpoints import devops
from backend.app.core import devops_metrics
from backend.app.services.devops_github import sha

def test_admin_monitoring_permission():
    with pytest.raises(HTTPException) as exc:
        devops.admin(SimpleNamespace(user_id='user',allows=lambda _:False))
    assert exc.value.status_code==403
    devops.admin(SimpleNamespace(user_id='admin',allows=lambda cap:cap=='intelligence:admin'))

@pytest.mark.asyncio
async def test_scrape_disabled_and_independent_secret(monkeypatch):
    monkeypatch.setattr(devops.settings,'devops_scrape_token','')
    with pytest.raises(HTTPException) as exc:
        await devops.metrics(None)
    assert exc.value.status_code==404
    monkeypatch.setattr(devops.settings,'devops_scrape_token','z'*40)
    with pytest.raises(HTTPException) as exc:
        await devops.metrics('Bearer unrelated-token')
    assert exc.value.status_code==403

def test_metrics_allowlisted_labels_and_histogram():
    devops_metrics.begin()
    devops_metrics.finish(403,0.2)
    result=devops_metrics.snapshot()
    assert result['status_counts']['4xx']>=1
    assert result['security_counts']['403']>=1
    output=devops_metrics.prometheus_text()
    assert 'jansahayak_http_duration_seconds_bucket{le="+Inf"}' in output
    assert 'status_class="4xx"' in output
    assert 'request_id' not in output and 'grievance_id' not in output

def test_commit_metadata_rejects_arbitrary_values():
    assert sha('a'*40)=='a'*40
    assert sha('https://example.invalid') is None
