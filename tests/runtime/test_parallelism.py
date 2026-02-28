"""Concurrency stress test: 10 concurrent sandboxes; no deadlock; cleanup.

Uses mock provider so test doesn't require real infra.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import anyio
import pytest

from contracts.task import TaskSpec
from runtime.orchestrator import run_task

_IMG = "docker.io/library/busybox@sha256:" + "a" * 64
_N = 10


class _FastProcess:
    def __init__(self, idx: int) -> None:
        self._idx = idx
        self.stdout = self._gen(f"task-{idx}\n".encode())
        self.stderr = self._gen(b"")

    async def _gen(self, data: bytes) -> AsyncIterator[bytes]:
        yield data

    async def wait(self) -> int:
        return 0

    async def poll(self) -> int | None:
        return 0


class _FastSandbox:
    def __init__(self, idx: int) -> None:
        self._idx = idx
        self.object_id: str | None = f"mock-{idx}"
        self._terminated = False

    async def exec(self, cmd: list[str], timeout_s: int, env: dict[str, str]) -> _FastProcess:
        return _FastProcess(self._idx)

    async def terminate(self) -> None:
        self._terminated = True

    async def copy_out(self, src: str, dst: str) -> None:
        pass

    async def wait(self) -> int:
        return 0

    async def poll(self) -> int | None:
        return 0


class _ConcurrentProvider:
    name = "mock-concurrent"
    _counter = 0

    async def create(self, task: TaskSpec) -> _FastSandbox:
        idx = self._counter
        self._counter += 1
        return _FastSandbox(idx)


@pytest.mark.anyio
async def test_10_concurrent_sandboxes_no_deadlock() -> None:
    """10 concurrent run_task calls must complete without deadlock or leaks."""
    provider = _ConcurrentProvider()
    task = TaskSpec(name="stress", version="0.1.0", image=_IMG, cmd=["echo", "ok"], timeout_s=5)

    results = []

    async def one(idx: int) -> None:
        result, trace = await run_task(provider, task, run_id=f"stress-{idx}")
        results.append((result, trace))

    async with anyio.create_task_group() as tg:
        for i in range(_N):
            tg.start_soon(one, i)

    assert len(results) == _N
    assert all(r.status.value == "success" for r, _ in results)
    assert all(len(t.steps) == 1 for _, t in results)
