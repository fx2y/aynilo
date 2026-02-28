"""Unit tests for runtime/orchestrator.py run_task; uses conftest mock providers."""

from __future__ import annotations

import pytest

from contracts.result import ResultSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec
from contracts.trace import TraceSpec
from runtime.orchestrator import build_exec_env, run_task
from tests.runtime.conftest import MockProvider

_IMG = "docker.io/library/busybox@sha256:" + "a" * 64


@pytest.mark.anyio
async def test_run_task_success() -> None:
    provider = MockProvider(stdout=b"hello\n", exit_code=0)
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["echo", "hello"])
    result, trace = await run_task(provider, task)

    assert isinstance(result, ResultSpec)
    assert isinstance(trace, TraceSpec)
    assert result.status == RunStatus.SUCCESS
    assert result.exit_code == 0
    assert result.trace_id == trace.trace_id
    assert len(trace.steps) == 1
    assert "hello" in trace.steps[0].stdout


@pytest.mark.anyio
async def test_run_task_failure() -> None:
    provider = MockProvider(exit_code=1)
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["false"])
    result, _trace = await run_task(provider, task)

    assert result.status == RunStatus.FAILURE
    assert result.exit_code == 1


@pytest.mark.anyio
async def test_run_task_result_shape() -> None:
    """ResultSpec fields must match TaskSpec and TraceSpec."""
    provider = MockProvider()
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["echo"])
    result, trace = await run_task(provider, task, run_id="test-run-id")

    assert result.run_id == "test-run-id"
    assert result.task_id == task.task_id
    assert result.trace_id == trace.trace_id
    assert trace.run_id == "test-run-id"
    assert trace.meta.provider == "mock"
    assert trace.meta.sandbox_id == "mock-sandbox-id"


def test_build_exec_env_whitelist() -> None:
    """build_exec_env must never include unrelated env vars."""
    task_env = {"MY_VAR": "hello"}
    env = build_exec_env(task_env, run_id="r1", seed=42)

    assert env["MY_VAR"] == "hello"
    assert env["RUN_ID"] == "r1"
    assert env["SEED"] == "42"
    assert "HOST_SECRET" not in env
    assert set(env.keys()) == {"MY_VAR", "RUN_ID", "SEED"}
