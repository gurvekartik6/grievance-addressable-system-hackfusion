from backend.app.agents import private_semantic as semantic


def test_advisory_reuse_is_scoped_and_expires(monkeypatch):
    calls = []

    class Matrix:
        def __matmul__(self, vector):
            return [0.9]

    class Model:
        def encode(self, texts, **options):
            calls.append(1)
            return [[1]]

    monkeypatch.setattr(semantic, "embedding_model", lambda path: Model())
    monkeypatch.setattr(semantic, "catalog_vectors", lambda *args: Matrix())
    monkeypatch.setattr(semantic, "_recent", {})
    monkeypatch.setattr(semantic, "monotonic", lambda: 1)

    def rank(owner="first", label="Water", description="test description"):
        return semantic.rank_categories("model", description, [("D1", label, "Services")], owner)

    rank().clear()
    assert rank() == ["D1"] and len(calls) == 1
    assert "test description" not in repr(semantic._recent)
    rank("second")
    rank(label="Road")
    rank(description="new description")
    assert len(calls) == 4
    monkeypatch.setattr(semantic, "monotonic", lambda: 62)
    rank()
    assert len(calls) == 5


def test_timings_use_only_route_templates(caplog):
    import asyncio
    import logging
    from types import SimpleNamespace
    from backend.app.middleware.devops_metrics import MetricsMiddleware

    async def endpoint(scope, receive, send):
        scope["route"] = SimpleNamespace(path="/cases/{reference}")
        await send({"type": "http.response.start", "status": 200})

    async def accept(message):
        pass

    async def exercise():
        middleware = MetricsMiddleware(endpoint)
        for _ in range(2):
            await middleware({"type": "http", "path": "/cases/private-reference"}, None, accept)
        assert [sample[:3] for sample in middleware.timings] == [
            ("/cases/{reference}", 200, True),
            ("/cases/{reference}", 200, False),
        ]
        assert middleware.timings.maxlen == 1024

    with caplog.at_level(logging.INFO):
        asyncio.run(exercise())
    assert "private-reference" not in caplog.text
