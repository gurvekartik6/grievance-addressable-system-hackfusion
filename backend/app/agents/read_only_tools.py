"""Request-local orchestration for trusted, independent read-only adapters.

Mutation tools must remain behind their existing transactional authorization gates.
Adapters must implement their own I/O timeouts and must not share database sessions.
"""
import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable, Mapping

@dataclass(frozen=True)
class ReadTool:
    run: Callable[[Mapping[str, object]], Awaitable[object]]
    dependencies: tuple[str, ...] = ()
    timeout: float = 5.0

async def execute_read_plan(registry: Mapping[str, ReadTool], selected: tuple[str, ...],
                            *, permitted: frozenset[str]) -> dict:
    """Execute each selected tool once; block dependents of unsuccessful tools."""
    if len(selected) > 16 or len(set(selected)) != len(selected):
        raise ValueError("Invalid tool plan size or duplicate")
    names = set(selected)
    if not names <= permitted or not names <= registry.keys():
        raise PermissionError("Tool not permitted")
    for name in selected:
        spec = registry[name]
        if not set(spec.dependencies) <= names or not 0 < spec.timeout <= 30:
            raise ValueError("Invalid tool dependencies or timeout")
    # Validate the entire dependency graph before invoking any adapter.
    remaining = set(names)
    layers = []
    while remaining:
        ready = tuple(n for n in selected if n in remaining and not set(registry[n].dependencies) & remaining)
        if not ready:
            raise ValueError("Cyclic tool dependencies")
        layers.append(ready)
        remaining.difference_update(ready)
    results = {}
    async def invoke(name):
        spec = registry[name]
        if any(results[d]["status"] != "completed" for d in spec.dependencies):
            return {"status": "blocked"}
        try:
            value = await asyncio.wait_for(spec.run({d: results[d]["value"] for d in spec.dependencies}), spec.timeout)
            return {"status": "completed", "value": value}
        except TimeoutError:
            return {"status": "timeout"}
        except Exception:
            return {"status": "failed"}
    for layer in layers:
        for offset in range(0, len(layer), 4):
            batch = layer[offset:offset+4]
            outcomes = await asyncio.gather(*(invoke(n) for n in batch))
            results.update(zip(batch, outcomes))
    return results
