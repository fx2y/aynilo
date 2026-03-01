"""Env executor: harborless train-time execution via SandboxProvider ABI.

Harbor binary is never required; all execution routes through SandboxProvider.
Implements ToolExecutor protocol using the same LocalProvider/ModalProvider as run_task.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import anyio

from contracts.task import TaskSpec
from runtime.abi import ProcessHandle, SandboxHandle, SandboxProvider


async def _read_all(stream: AsyncIterator[bytes], sink: list[bytes]) -> None:
    async for chunk in stream:
        sink.append(chunk)


async def _drain_proc(proc: ProcessHandle) -> tuple[int, str, str]:
    """Concurrently drain stdout+stderr then await exit; return (code, out, err)."""
    out: list[bytes] = []
    err: list[bytes] = []
    async with anyio.create_task_group() as tg:
        tg.start_soon(_read_all, proc.stdout, out)
        tg.start_soon(_read_all, proc.stderr, err)
    code = await proc.wait()
    return code, b"".join(out).decode(errors="replace"), b"".join(err).decode(errors="replace")


def _build_exec_env(env: dict[str, str], ex_id: str) -> dict[str, str]:
    """Whitelist env + inject EX_ID; never inherit host os.environ."""
    return {**env, "EX_ID": ex_id}


class SandboxExecutor:
    """ToolExecutor backed by a SandboxProvider; sandbox reused across execute() calls.

    Usage:
        exe = SandboxExecutor(provider, base_task)
        code, out, err = await exe.execute(ex_id, ["run-tests.sh"], env={}, timeout_s=60)
        await exe.close()
    """

    def __init__(self, provider: SandboxProvider, base_task: TaskSpec) -> None:
        self._provider = provider
        self._task = base_task
        self._sbx: SandboxHandle | None = None
        self.name: str = f"sandbox:{provider.name}"

    async def _ensure_sandbox(self) -> SandboxHandle:
        if self._sbx is None:
            self._sbx = await self._provider.create(self._task)
        return self._sbx

    async def execute(
        self,
        ex_id: str,
        cmd: list[str],
        *,
        env: dict[str, str],
        timeout_s: int,
    ) -> tuple[int, str, str]:
        """Run cmd in sandbox; return (exit_code, stdout, stderr). Never raises on exec failure."""
        sbx = await self._ensure_sandbox()
        exec_env = _build_exec_env(env, ex_id)
        try:
            with anyio.move_on_after(timeout_s) as scope:
                proc = await sbx.exec(cmd, timeout_s, exec_env)
                code, out, err = await _drain_proc(proc)
            if scope.cancel_called:
                try:
                    await sbx.terminate()
                finally:
                    self._sbx = None
                return -1, "", f"timeout after {timeout_s}s"
        except Exception as exc:
            return -1, "", str(exc)
        return code, out, err

    async def close(self) -> None:
        """Terminate sandbox best-effort; idempotent."""
        if self._sbx is not None:
            try:
                await self._sbx.terminate()
            finally:
                self._sbx = None
