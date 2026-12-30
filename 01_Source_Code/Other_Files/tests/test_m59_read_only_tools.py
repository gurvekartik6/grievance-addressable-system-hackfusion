import asyncio
import pytest
from backend.app.agents.read_only_tools import ReadTool, execute_read_plan

def test_dependency_execution():
    async def first(_):
        return 2
    async def second(inputs):
        return inputs["first"] + 1
    registry = {"first": ReadTool(first), "second": ReadTool(second, ("first",))}
    result = asyncio.run(execute_read_plan(registry, ("second", "first"), permitted=frozenset(registry)))
    assert result["second"] == {"status": "completed", "value": 3}

def test_failure_blocks_dependents():
    async def fail(_):
        raise RuntimeError("private detail")
    async def forbidden(_):
        pytest.fail("Blocked adapter invoked")
    registry = {"first": ReadTool(fail), "second": ReadTool(forbidden, ("first",))}
    result = asyncio.run(execute_read_plan(registry, tuple(registry), permitted=frozenset(registry)))
    assert result == {"first": {"status": "failed"}, "second": {"status": "blocked"}}

def test_permission_and_cycle_validation():
    async def forbidden(_):
        pytest.fail("Invalid plan invoked")
    registry = {"a": ReadTool(forbidden, ("b",)), "b": ReadTool(forbidden, ("a",))}
    with pytest.raises(PermissionError):
        asyncio.run(execute_read_plan(registry, tuple(registry), permitted=frozenset()))
    with pytest.raises(ValueError):
        asyncio.run(execute_read_plan(registry, tuple(registry), permitted=frozenset(registry)))

def test_parallel_and_timeout():
    async def scenario():
        ready = asyncio.Event()
        async def first(_):
            await ready.wait()
            return 1
        async def second(_):
            ready.set()
            return 2
        async def slow(_):
            await asyncio.sleep(1)
        registry = {"a": ReadTool(first), "b": ReadTool(second), "c": ReadTool(slow, timeout=0.01)}
        result = await execute_read_plan(registry, tuple(registry), permitted=frozenset(registry))
        assert result["a"]["value"] == 1
        assert result["b"]["value"] == 2
        assert result["c"]["status"] == "timeout"
    asyncio.run(scenario())
