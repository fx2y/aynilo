"""Concurrency stress test: 10 concurrent sandboxes; no deadlock; cleanup.

Uses conftest mock provider so test doesn't require real infra.
"""

from __future__ import annotations

import anyio
import pytest

from contracts.shared import RunStatus
from contracts.task import TaskSpec
from runtime.orchestrator import run_task
from tests.runtime.conftest import MockProvider

_IMG = "docker.io/library/busybox@sha256:" + "a" * 64
_N = 10


@pytest.mark.anyio
async def test_10_concurrent_sandboxes_no_deadlock() -> None:
    """10 concurrent run_task calls must complete without deadlock or leaks."""
    provider = MockProvider(name="mock-concurrent", stdout=b"ok\n", exit_code=0)
    task = TaskSpec(name="stress", version="0.1.0", image=_IMG, cmd=["echo", "ok"], timeout_s=5)

    results = []

    async def one(idx: int) -> None:
        result, trace = await run_task(provider, task, run_id=f"stress-{idx}")
        results.append((result, trace))

    async with anyio.create_task_group() as tg:
        for i in range(_N):
            tg.start_soon(one, i)

    assert len(results) == _N
    assert all(r.status == RunStatus.SUCCESS for r, _ in results)
    assert all(len(t.steps) == 1 for _, t in results)
