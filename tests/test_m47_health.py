from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock

import pytest

from backend.app.api.v1.endpoints import devops
from backend.app.services import devops_probe, provider_diagnostic
from backend.app.agents.gemini import Gemini
from backend.app.agents.tracing import langfuse_enabled


@pytest.mark.asyncio
@pytest.mark.parametrize("trace_state", ["verified", "timeout"])
async def test_database_survives_monitoring_query_failure(monkeypatch, trace_state):
    now = datetime.now(timezone.utc)

    @asynccontextmanager
    async def factory():
        db = AsyncMock()
        async def execute(statement):
            if str(statement) == 'SELECT 1':
                return None
            raise RuntimeError('private database exception')
        db.execute.side_effect = execute
        yield db

    monkeypatch.setattr(devops, 'AsyncSessionFactory', factory)
    monkeypatch.setattr(devops, 'shared_heartbeat', AsyncMock(return_value={'at': now-timedelta(seconds=2), 'healthy': True}))
    monkeypatch.setattr(devops, 'provider_observation', AsyncMock(side_effect=RuntimeError('private provider error')))
    monkeypatch.setattr(provider_diagnostic, 'latest_diagnostic', AsyncMock(return_value={
        'status': 'completed', 'observed_at': now.isoformat(), 'gemini': 'verified',
        'semantic': 'embedding_index_missing', 'langfuse': trace_state,
    }))
    for key in ('GEMINI_API_KEY', 'LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY'):
        monkeypatch.setenv(key, 'test-only')
    monkeypatch.setenv('LANGFUSE_ENABLED', 'true')
    result = await devops.database_snapshot()
    assert result['state'] == 'connected'
    assert result['probe_ms'] >= 0
    assert result['worker'] == 'healthy'
    assert result['gemini'] == 'verified'
    assert result['semantic_model'] == 'embedding_index_missing'
    assert result['langfuse'] == trace_state
    assert result['partial_failures'] == {'gemini': 'unavailable', 'aggregates': 'unavailable'}
    assert 'private' not in str(result)


@pytest.mark.asyncio
async def test_database_failure_preserves_configuration(monkeypatch):
    @asynccontextmanager
    async def factory():
        db = AsyncMock()
        db.execute.side_effect = TimeoutError()
        yield db
    monkeypatch.setattr(devops, 'AsyncSessionFactory', factory)
    monkeypatch.setenv('GEMINI_API_KEY', 'test-only')
    result = await devops.database_snapshot()
    assert result['state'] == 'timed_out'
    assert result['gemini'] == 'configured_not_verified'
    assert result['worker'] == 'unconfirmed'


@pytest.mark.asyncio
async def test_prometheus_database_probe_independent_of_worker(monkeypatch):
    @asynccontextmanager
    async def factory():
        yield AsyncMock()
    monkeypatch.setattr(devops_probe, 'AsyncSessionFactory', factory)
    monkeypatch.setattr(devops_probe, 'shared_heartbeat', AsyncMock(side_effect=RuntimeError()))
    assert await devops_probe.probe() == (True, None)


@pytest.mark.asyncio
async def test_only_authorized_scrapes_are_observed(monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setattr(devops, '_last_scrape_at', None)
    monkeypatch.setattr(devops.settings, 'devops_scrape_token', 'z'*40)
    monkeypatch.setattr(devops_probe, 'infrastructure_metrics', AsyncMock(return_value=''))
    with pytest.raises(HTTPException):
        await devops.metrics('Bearer wrong')
    assert devops._last_scrape_at is None
    response = await devops.metrics('Bearer '+'z'*40)
    assert response.status_code == 200
    assert devops._last_scrape_at is not None


def test_provider_configuration_normalization(monkeypatch):
    monkeypatch.setenv('LANGFUSE_ENABLED', ' TRUE ')
    assert langfuse_enabled()
    monkeypatch.setenv('GEMINI_API_KEY', ' test-only ')
    monkeypatch.setenv('GEMINI_MODEL', ' models/gemini-flash-latest ')
    monkeypatch.setenv('GEMINI_EMBEDDING_MODEL', '')
    gemini = Gemini()
    assert gemini.model == 'gemini-flash-latest'
    assert gemini.embedding_model == 'gemini-embedding-001'
    assert gemini.key == 'test-only'
    with pytest.raises(ValueError):
        Gemini(model='https://example.invalid')

def test_otel_observation_requires_export_result(monkeypatch):
    from backend.app.core import devops_tracing
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import SpanExportResult
    from time import time_ns
    monkeypatch.setattr(devops_tracing.settings, 'devops_otlp_endpoint', 'https://collector.example.test/v1/traces')
    monkeypatch.setattr(devops_tracing.settings, 'devops_trace_sample_rate', 1.0)
    monkeypatch.setattr(OTLPSpanExporter, 'export', lambda self, spans: SpanExportResult.SUCCESS)
    devops_tracing.start_tracing()
    try:
        assert devops_tracing.status() == 'configured_not_verified'
        start=time_ns()
        devops_tracing.record_http(200,start,time_ns())
        assert devops_tracing._provider.force_flush()
        assert devops_tracing.status() == 'export_succeeded'
        assert devops_tracing.observed_at() is not None
        monkeypatch.setattr(OTLPSpanExporter, 'export', lambda self, spans: SpanExportResult.FAILURE)
        start=time_ns()
        devops_tracing.record_http(503,start,time_ns())
        assert devops_tracing._provider.force_flush()
        assert devops_tracing.status() == 'export_failed'
    finally:
        devops_tracing.stop_tracing()
