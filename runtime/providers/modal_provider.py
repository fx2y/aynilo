"""Modal Sandbox provider adapter.

Thin glue over modal.Sandbox; preserves object_id for operator debugging.
All policy (timeout, env whitelisting, trace assembly) stays in orchestrator.

Modal is an optional dep: import only inside methods to avoid import errors
in environments without Modal creds/package installed.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Mapping
from typing import Any

from contracts.task import TaskSpec
from runtime.abi import ProcessHandle, SandboxHandle


class ModalProcess:
    """Wraps modal ContainerProcess; exposes ProcessHandle-compatible interface."""

    def __init__(self, proc: Any) -> None:
        self._proc = proc
        self.stdout: AsyncIterator[bytes] = _iter_stream(proc.stdout)
        self.stderr: AsyncIterator[bytes] = _iter_stream(proc.stderr)

    async def wait(self) -> int:
        return int(await self._proc.wait.aio())

    async def poll(self) -> int | None:
        result = await self._proc.poll.aio()
        return None if result is None else int(result)


async def _iter_stream(stream: Any) -> AsyncIterator[bytes]:
    async for chunk in stream:
        yield chunk if isinstance(chunk, bytes) else chunk.encode()


class ModalSandbox:
    """Wraps modal.Sandbox; implements SandboxHandle protocol."""

    def __init__(self, sbx: Any) -> None:
        self._sbx = sbx
        self.object_id: str | None = getattr(sbx, "object_id", None)

    async def exec(
        self,
        cmd: list[str],
        timeout_s: int,
        env: Mapping[str, str],
    ) -> ProcessHandle:
        # Modal exec() has no native per-exec env; inject via POSIX `env` prefix.
        env_args = [f"{k}={v}" for k, v in sorted(env.items())]
        full_cmd = ["env", "--", *env_args, *cmd] if env_args else cmd
        proc = await self._sbx.exec.aio(*full_cmd, timeout=timeout_s)
        return ModalProcess(proc)

    async def terminate(self) -> None:
        """Idempotent: no-op if sandbox already finished."""
        with contextlib.suppress(Exception):
            await self._sbx.terminate.aio()

    async def copy_out(self, src: str, dst: str) -> None:
        raise NotImplementedError("Modal copy_out not yet implemented")

    async def wait(self) -> int:
        return int(await self._sbx.wait.aio())

    async def poll(self) -> int | None:
        result = await self._sbx.poll.aio()
        return None if result is None else int(result)


class ModalProvider:
    """SandboxProvider backed by Modal Sandboxes."""

    name: str = "modal"

    async def create(self, task: TaskSpec) -> SandboxHandle:
        """Create a Modal Sandbox for task; requires an app context or lookup."""
        import modal

        image = modal.Image.from_registry(task.image)
        # Lookup or create ephemeral app for sandbox (use async interface)
        app = await modal.App.lookup.aio("aynilo-sandbox", create_if_missing=True)
        sbx = await modal.Sandbox.create.aio(
            image=image,
            name=f"aynilo-{task.task_id[:16]}",
            app=app,
        )
        return ModalSandbox(sbx)
