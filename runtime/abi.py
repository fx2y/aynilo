"""Runtime ABI: Protocol definitions for ProcessHandle, SandboxHandle, SandboxProvider."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from typing import Protocol, runtime_checkable

from contracts.task import TaskSpec


@runtime_checkable
class ProcessHandle(Protocol):
    """Abstraction over a running process inside a sandbox."""

    stdout: AsyncIterator[bytes]
    stderr: AsyncIterator[bytes]

    async def wait(self) -> int:
        """Block until process exits; return exit code."""
        ...

    async def poll(self) -> int | None:
        """Non-blocking check; return exit code or None if still running."""
        ...


@runtime_checkable
class SandboxHandle(Protocol):
    """Abstraction over a running sandbox container."""

    object_id: str | None  # provider-specific ID for operator debugging

    async def exec(self, cmd: list[str], timeout_s: int, env: Mapping[str, str]) -> ProcessHandle:
        """Run cmd inside the sandbox; return a handle to the running process."""
        ...

    async def terminate(self) -> None:
        """Best-effort stop; idempotent (no-op if already done)."""
        ...

    async def copy_out(self, src: str, dst: str) -> None:
        """Copy file from sandbox path src to local path dst."""
        ...

    async def wait(self) -> int:
        """Block until the sandbox's PID1 exits; return exit code."""
        ...

    async def poll(self) -> int | None:
        """Non-blocking PID1 status check."""
        ...


@runtime_checkable
class SandboxProvider(Protocol):
    """Factory: given a TaskSpec, produce a running SandboxHandle."""

    name: str

    async def create(self, task: TaskSpec) -> SandboxHandle:
        """Spin up a sandbox for task; return handle."""
        ...
