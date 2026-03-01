"""Tests: SandboxExecutor ToolExecutor protocol implementation."""

from __future__ import annotations

import anyio
import pytest

from contracts.task import TaskSpec
from envs.abi import ToolExecutor
from envs.executor import SandboxExecutor
from tests.runtime.conftest import MockProcess, MockProvider, MockSandbox

_IMAGE = "docker.io/library/busybox@sha256:" + "a" * 64

_BASE_TASK = TaskSpec(
    name="rl-base",
    version="0.1.0",
    image=_IMAGE,
    cmd=["sleep", "infinity"],
    timeout_s=60,
)


class TestSandboxExecutorProtocol:
    def test_satisfies_tool_executor_protocol(self) -> None:
        provider = MockProvider()
        exe = SandboxExecutor(provider, _BASE_TASK)
        assert isinstance(exe, ToolExecutor)

    def test_name_encodes_provider(self) -> None:
        provider = MockProvider(name="local")
        exe = SandboxExecutor(provider, _BASE_TASK)
        assert exe.name == "sandbox:local"


@pytest.mark.anyio
class TestSandboxExecutorExecution:
    async def test_execute_returns_stdout(self) -> None:
        provider = MockProvider(stdout=b"hello\n", exit_code=0)
        exe = SandboxExecutor(provider, _BASE_TASK)
        code, out, err = await exe.execute("ex1", ["echo", "hello"], env={}, timeout_s=5)
        assert code == 0
        assert out == "hello\n"
        assert err == ""

    async def test_execute_returns_stderr_and_exit_code(self) -> None:
        provider = MockProvider(stdout=b"", stderr=b"oops\n", exit_code=1)
        exe = SandboxExecutor(provider, _BASE_TASK)
        code, _out, err = await exe.execute("ex1", ["bad-cmd"], env={}, timeout_s=5)
        assert code == 1
        assert err == "oops\n"

    async def test_execute_injects_ex_id_into_env(self) -> None:
        """Verify EX_ID is injected by checking sandbox receives right env via mock."""
        received: list[dict] = []

        class _TrackingSandbox(MockSandbox):
            async def exec(self, cmd, timeout_s, env):  # type: ignore[override]
                received.append(dict(env))
                return MockProcess()

        class _TrackingProvider(MockProvider):
            async def create(self, task) -> _TrackingSandbox:  # type: ignore[override]
                return _TrackingSandbox()

        exe = SandboxExecutor(_TrackingProvider(), _BASE_TASK)
        await exe.execute("my-ex-id", ["run"], env={"EXTRA": "val"}, timeout_s=5)
        assert received[0]["EX_ID"] == "my-ex-id"
        assert received[0]["EXTRA"] == "val"

    async def test_sandbox_reused_across_calls(self) -> None:
        create_calls = [0]

        class _CountingProvider(MockProvider):
            async def create(self, task) -> MockSandbox:  # type: ignore[override]
                create_calls[0] += 1
                return MockSandbox()

        exe = SandboxExecutor(_CountingProvider(), _BASE_TASK)
        await exe.execute("e1", ["cmd1"], env={}, timeout_s=5)
        await exe.execute("e2", ["cmd2"], env={}, timeout_s=5)
        assert create_calls[0] == 1  # only created once

    async def test_execute_handles_exec_error_gracefully(self) -> None:
        provider = MockProvider(exec_error=RuntimeError("sandbox gone"))
        exe = SandboxExecutor(provider, _BASE_TASK)
        code, _out, err = await exe.execute("ex1", ["cmd"], env={}, timeout_s=5)
        assert code == -1
        assert "sandbox gone" in err

    async def test_close_terminates_sandbox(self) -> None:
        terminated = [False]

        class _TrackSandbox(MockSandbox):
            async def terminate(self) -> None:
                terminated[0] = True

        class _TP(MockProvider):
            async def create(self, task) -> _TrackSandbox:  # type: ignore[override]
                return _TrackSandbox()

        exe = SandboxExecutor(_TP(), _BASE_TASK)
        await exe.execute("e1", ["cmd"], env={}, timeout_s=5)
        await exe.close()
        assert terminated[0]

    async def test_close_idempotent(self) -> None:
        """Double close must not raise."""
        provider = MockProvider()
        exe = SandboxExecutor(provider, _BASE_TASK)
        await exe.execute("e1", ["cmd"], env={}, timeout_s=5)
        await exe.close()
        await exe.close()  # must not raise

    async def test_execute_timeout_terminates_sandbox(self) -> None:
        terminated = [False]

        class _SlowProcess:
            def __init__(self) -> None:
                self.stdout = self._never()
                self.stderr = self._never()

            async def _never(self):
                while True:
                    await anyio.sleep(10)
                    yield b""

            async def wait(self) -> int:
                await anyio.sleep(10)
                return 0

            async def poll(self) -> int | None:
                return None

        class _SlowSandbox(MockSandbox):
            async def exec(self, cmd, timeout_s, env):  # type: ignore[override]
                return _SlowProcess()

            async def terminate(self) -> None:
                terminated[0] = True

        class _SlowProvider(MockProvider):
            async def create(self, task) -> _SlowSandbox:  # type: ignore[override]
                return _SlowSandbox()

        exe = SandboxExecutor(_SlowProvider(), _BASE_TASK)
        code, out, err = await exe.execute("e1", ["sleep", "999"], env={}, timeout_s=1)
        assert code == -1
        assert out == ""
        assert "timeout after 1s" in err
        assert terminated[0]
