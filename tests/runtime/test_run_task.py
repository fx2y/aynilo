"""Unit tests for runtime/orchestrator.py run_task; uses conftest mock providers."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Mapping
from pathlib import Path

import anyio
import pytest

from contracts.result import ResultSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec
from contracts.trace import TraceSpec
from runtime.abi import SandboxHandle
from runtime.assets import artifact_cache_dir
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


@pytest.mark.anyio
async def test_run_task_collects_output_artifacts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    provider = MockProvider(copy_out_files={"/work/out.txt": b"artifact\n"})
    task = TaskSpec(
        name="t",
        version="0.1.0",
        image=_IMG,
        cmd=["echo"],
        outputs=["/work/out.txt"],
    )

    result, trace = await run_task(provider, task, run_id="artifact-run")

    digest = hashlib.sha256(b"artifact\n").hexdigest()
    assert result.status == RunStatus.SUCCESS
    assert result.artifact_refs == [digest]
    assert trace.artifacts == [digest]
    assert (artifact_cache_dir() / digest).read_bytes() == b"artifact\n"


@pytest.mark.anyio
async def test_run_task_create_error_returns_error_result() -> None:
    provider = MockProvider(create_error=RuntimeError("create exploded"))
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["echo"])

    result, trace = await run_task(provider, task)

    assert result.status == RunStatus.ERROR
    assert result.error == "create exploded"
    assert trace.meta.sandbox_id is None
    assert trace.steps[0].stderr == "create exploded"


@pytest.mark.anyio
async def test_run_task_exec_error_returns_error_result() -> None:
    provider = MockProvider(exec_error=RuntimeError("exec exploded"))
    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["echo"])

    result, trace = await run_task(provider, task)

    assert result.status == RunStatus.ERROR
    assert result.error == "exec exploded"
    assert trace.meta.sandbox_id == "mock-sandbox-id"
    assert trace.steps[0].stderr == "exec exploded"


@pytest.mark.anyio
async def test_run_task_timeout_sets_error_message() -> None:
    class _NeverEndingProcess:
        def __init__(self) -> None:
            self.stdout = self._stream()
            self.stderr = self._stream()

        async def wait(self) -> int:
            await anyio.sleep(60)
            return 0

        async def poll(self) -> int | None:
            return None

        @staticmethod
        async def _stream() -> AsyncIterator[bytes]:
            await anyio.sleep(60)
            if False:
                yield b""

    class _SlowSandbox:
        object_id: str | None = "slow-sandbox"

        async def exec(
            self,
            cmd: list[str],
            timeout_s: int,
            env: Mapping[str, str],
        ) -> _NeverEndingProcess:
            return _NeverEndingProcess()

        async def terminate(self) -> None:
            pass

        async def copy_out(self, src: str, dst: str) -> None:
            raise AssertionError("copy_out should not run on timeout")

        async def wait(self) -> int:
            return 0

        async def poll(self) -> int | None:
            return None

    class _SlowProvider:
        name = "mock-slow"

        async def create(self, task: TaskSpec) -> SandboxHandle:
            return _SlowSandbox()

    task = TaskSpec(name="t", version="0.1.0", image=_IMG, cmd=["sleep", "1"], timeout_s=0)
    result, trace = await run_task(_SlowProvider(), task)

    assert result.status == RunStatus.TIMEOUT
    assert result.error == "timed out after 0s"
    assert trace.steps[0].stderr == "timed out after 0s"


def test_build_exec_env_whitelist() -> None:
    """build_exec_env must never include unrelated env vars."""
    task_env = {"MY_VAR": "hello"}
    env = build_exec_env(task_env, run_id="r1", seed=42)

    assert env["MY_VAR"] == "hello"
    assert env["RUN_ID"] == "r1"
    assert env["SEED"] == "42"
    assert "HOST_SECRET" not in env
    assert set(env.keys()) == {"MY_VAR", "RUN_ID", "SEED"}
