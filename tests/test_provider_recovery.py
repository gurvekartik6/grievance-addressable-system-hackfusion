import asyncio
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.app.agents import provider_router as routing
from backend.app.agents.gemini import GeminiFailure
from backend.app.agents.tracing import langfuse_configured
from backend.app.api.v1.endpoints.devops import configured_states
from backend.app.models.registry import IdempotencyRecord as Record
from backend.app.services import provider_cooldown as cooldown
from backend.app.services import provider_diagnostic as diagnostic


@pytest.mark.parametrize("flag", [" TRUE ", "1", "yes", "on"])
def test_consistent_configuration(monkeypatch, flag):
    monkeypatch.setenv("LANGFUSE_ENABLED", flag)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "example")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "example")
    assert langfuse_configured()
    assert configured_states()["langfuse"] == "configured_not_verified"
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "  ")
    assert not langfuse_configured()


@pytest.mark.asyncio
async def test_timeout_and_delayed_visibility(monkeypatch):
    tid = "b" * 32
    monkeypatch.setattr(diagnostic, "create_trace", lambda _: ("submitted", tid))
    monkeypatch.setattr(diagnostic, "trace_visible", Mock(side_effect=[TimeoutError(), False, True]))
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    assert await diagnostic.check_trace(tid) == ("timeout", tid)
    assert await diagnostic.check_trace(tid) == ("verified", tid)


@pytest.mark.asyncio
async def test_monitor_opt_in(monkeypatch):
    run = AsyncMock()
    monkeypatch.setattr(diagnostic, "run_once", run)
    await diagnostic.monitor("one", 0)
    run.assert_awaited_once_with("one")
    monkeypatch.setattr(asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError()))
    with pytest.raises(asyncio.CancelledError):
        await diagnostic.monitor("two", 30)
    assert run.await_args.args[0].startswith("scheduled-")
    asyncio.sleep.assert_awaited_once_with(1800)


@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION") != "1", reason="Disposable PostgreSQL only")
@pytest.mark.asyncio
async def test_other_worker_skips_failed_provider_then_recovers(monkeypatch):
    from backend.app.infrastructure.database import session
    from scripts.isolated_target import require_isolated_target

    url = os.environ["DATABASE_URL"]
    require_isolated_target(url)
    engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://"))
    factory = async_sessionmaker(engine)
    monkeypatch.setattr(session, "AsyncSessionFactory", factory)
    monkeypatch.setenv("AI_PROVIDER_ORDER", "groq,gemini,openrouter")
    monkeypatch.setattr(routing, "_cooldown", {})
    scope = Record.scope == cooldown.SCOPE

    async def request(outcomes):
        router = routing.ProviderRouter(Mock())
        router._classify = Mock(side_effect=outcomes)
        async with cooldown.shared_backoff(router):
            assert router.classify("synthetic", {"C003": "Leak"}) == "ok"
        return router.last_provider

    try:
        assert await request([GeminiFailure("quota_exceeded"),
                              GeminiFailure("provider_unavailable"), "ok"]) == "openrouter"
        routing._cooldown.clear()
        assert await request(["ok"]) == "openrouter"
        async with factory.begin() as db:
            await db.execute(update(Record).where(scope).values(
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
        assert await request(["ok"]) == "groq"
    finally:
        async with factory.begin() as db:
            await db.execute(delete(Record).where(scope))
        await engine.dispose()


@pytest.mark.asyncio
async def test_alternate_provider_does_not_report_gemini_recovery(monkeypatch):
    from backend.app.api.v1.endpoints import intelligence
    from backend.app.services import worker_health
    from scripts.data_validation.loader import load_all_datasets

    observed = AsyncMock()
    monkeypatch.setenv("AI_MULTI_PROVIDER_ENABLED", "true")
    monkeypatch.setattr(worker_health, "record_provider_observation", observed)
    monkeypatch.setattr(intelligence, "_last_started", float("-inf"))

    async def succeed(db, router, *args, **kwargs):
        router.last_provider = "openrouter"
        router.failures = [{"provider": "gemini", "code": "quota_exceeded"}]
        return {"classification_provider": "openrouter"}

    monkeypatch.setattr(intelligence, "run_synthetic", succeed)
    data = load_all_datasets()
    source = intelligence.eligible_rows(data)[0]["grievance_id"]
    await intelligence.provider_demo(None, data, source, True)
    observed.assert_awaited_once_with(False, "quota_exceeded")
