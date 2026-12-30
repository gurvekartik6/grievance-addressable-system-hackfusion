"""Run from the repository root with python -m scripts.profile_m52 on disposable localhost only."""

import asyncio
import statistics
import time
import uuid

import httpx
from sqlalchemy import event
from sqlalchemy.engine import make_url

from scripts.isolated_target import require_isolated_target

ROUTES = {
    "public": ("health/live", "health/ready"),
    "citizen": (
        "categories",
        "me",
        "citizen/drafts",
        "citizen/grievances",
        "workspace/access",
        "workspace/notifications",
        "citizen/intake-assistance",
    ),
    "admin": ("admin/operations", "admin/operations/failures", "admin/service-performance"),
    "department": (
        "workspace/role-context",
        "workspace/grievances?mode=department",
        "workspace/support-requests",
        "workspace/department-options",
    ),
    "officer": (
        "workspace/grievances?mode=officer",
        "officer/work-orders",
        "workspace/completed-work",
    ),
}
GRANTS = {
    "public": (),
    "citizen": ("citizen:self", "category:read"),
    "admin": ("intelligence:admin",),
    "department": ("execution:write",),
    "officer": ("execution:write", "field:assigned_only"),
}


async def profile():
    from backend.app.core.config import settings

    require_isolated_target(settings.database_url)
    if make_url(settings.database_url).host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Local disposable database required")
    from backend.app.core.auth import principal, Principal
    from backend.app.infrastructure.database.engine import engine
    from backend.app.main import app

    calls = 0

    def record(*args):
        nonlocal calls
        calls += 1

    async def request(client, path):
        start = time.perf_counter()
        url = "/api/v1/" + path
        if path == "citizen/intake-assistance":
            result = await client.post(url, json={"description": "Water leak in Mudkhed"})
        else:
            result = await client.get(url)
        result.raise_for_status()
        return (time.perf_counter() - start) * 1000

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    overrides = app.dependency_overrides.copy()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            for role, paths in ROUTES.items():
                actors = [
                    Principal(frozenset((g, None) for g in GRANTS[role]), uuid.uuid4())
                    for _ in range(8)
                ]

                def fixture():
                    return actors[0]

                app.dependency_overrides[principal] = fixture
                for path in paths:
                    calls = 0
                    first = await request(client, path)
                    count = calls
                    warm = [await request(client, path) for _ in range(30)]
                    from contextvars import ContextVar

                    current = ContextVar("actor")

                    async def concurrent(actor):
                        current.set(actor)
                        return await request(client, path)

                    app.dependency_overrides[principal] = lambda: current.get()
                    batch = await asyncio.gather(*(concurrent(actor) for actor in actors))
                    app.dependency_overrides[principal] = fixture
                    print(
                        "RESULT",
                        path,
                        count,
                        *[
                            round(v, 2)
                            for v in (first, statistics.median(warm), sorted(warm)[28], max(batch))
                        ],
                        flush=True,
                    )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides)
        event.remove(engine.sync_engine, "before_cursor_execute", record)
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(profile())
