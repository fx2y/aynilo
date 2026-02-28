"""Unit tests for runtime/orchestrator.py run_task; uses mock providers."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from contracts.result import ResultSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec
from contracts.trace import TraceSpec
from runtime.orchestrator import build_exec_env, run_task

_IMG = "docker.io/library/busybox@sha256:" + "a" * 64


# --- Minimal mock provider ---


class _MockProcess:
    def __init__(self, stdout: bytes, stderr: bytes, exit_code: int) -> None:
        self._stdout = stdout
        self._stderr = stderr
        self._code = exit_code
        self.stdout = self._gen_stdout()
        self.stderr = self._gen_stderr()

    async def _gen_stdout(self) -> AsyncIterator[bytes]:  # type: ignore[override]
        yield self._stdout

    async def _gen_stderr(self) -> AsyncIterator[bytes]:  # type: ignore[override]
        yield self._stderr

    async def wait(self) -> int:
        return self._code

    async def poll(self) -> int | None:
        return self._code


class _MockSandbox:
    def __init__(self, stdout: bytes = b"ok\n", stderr: bytes = b"", exit_code: int = 0) -> None:
        self._stdout = stdout
        self._stderr = stderr
        self._exit = exit_code
        self.object_id: str | None = "mock-sandbox-id"

    async def exec(self, cmd: list[str], timeout_s: int, env: dict[str, str]) -> _MockProcess:
        return _MockProcess(self._stdout, self._stderr, self._exit)

    async def terminate(self) -> None:
        pass

    async def copy_out(self, src: str, dst: str) -> None:
        pass

    async def wait(self) -> int:
        return self._exit

    async def poll(self) -> int | None:
        return self._exit


class _MockProvider:
    name = "mock"

    def __init__(self, **kwargs: object) -> None:
        self._kw = kwargs

    async def create(self, task: TaskSpec) -> _MockSandbox:
        return _MockSandbox(**self._kw)  # type: ignore[arg-type]


# --- Tests ---


@pytest.mark.anyio
async def test_run_task_success() -> None:
    provider = _MockProvider(stdout=b"hello\n", exit_code=0)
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
    provider = _MockProvider(exit_code=1)
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["false"])
    result, _trace = await run_task(provider, task)

    assert result.status == RunStatus.FAILURE
    assert result.exit_code == 1


@pytest.mark.anyio
async def test_run_task_result_shape() -> None:
    """ResultSpec fields must match TaskSpec and TraceSpec."""
    provider = _MockProvider()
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
    # HOST_SECRET must not leak (not in task_env)
    assert "HOST_SECRET" not in env
    # Verify it's exactly the expected keys
    assert set(env.keys()) == {"MY_VAR", "RUN_ID", "SEED"}
