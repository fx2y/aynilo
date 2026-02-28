"""Local provider: docker/podman-backed sandbox.

Architecture:
- PID1 = sleep infinity (avoids signal quirks)
- Real commands run via exec (not PID1)
- stdout/stderr streamed from attached exec subprocess (not docker logs)
- Best-effort cleanup: already-dead containers are non-fatal
"""

from __future__ import annotations

import asyncio
import uuid
from asyncio import subprocess as asproc

from contracts.shared import MountSpec
from contracts.task import TaskSpec
from runtime.assets import plan_mounts
from runtime.providers.local_engine import Engine, detect_engine


class LocalProcess:
    """Wraps an asyncio subprocess from 'engine exec'."""

    def __init__(self, proc: asyncio.subprocess.Process) -> None:
        self._proc = proc
        self.stdout = _stream_reader(proc.stdout)
        self.stderr = _stream_reader(proc.stderr)

    async def wait(self) -> int:
        code = await self._proc.wait()
        return code if code is not None else -1

    async def poll(self) -> int | None:
        return self._proc.returncode


async def _stream_reader(
    stream: asyncio.StreamReader | None,
) -> AsyncIterator[bytes]:
    """Yield chunks from a StreamReader; handle None stream."""
    if stream is None:
        return
    while True:
        chunk = await stream.read(4096)
        if not chunk:
            break
        yield chunk


# Re-export the type alias for type checkers
from collections.abc import AsyncIterator  # noqa: E402


class LocalSandbox:
    """Wraps a running 'engine run -d sleep infinity' container."""

    def __init__(self, engine: Engine, name: str) -> None:
        self._engine = engine
        self._name = name
        self.object_id: str | None = name

    async def exec(
        self,
        cmd: list[str],
        timeout_s: int,
        env: dict[str, str],
    ) -> LocalProcess:
        """Run cmd inside the container via engine exec; stream output."""
        env_flags: list[str] = []
        for k, v in env.items():
            env_flags += ["-e", f"{k}={v}"]
        full_cmd = [self._engine.binary, "exec", *env_flags, self._name, *cmd]
        proc = await asyncio.create_subprocess_exec(
            *full_cmd,
            stdout=asproc.PIPE,
            stderr=asproc.PIPE,
        )
        return LocalProcess(proc)

    async def terminate(self) -> None:
        """Kill container best-effort; non-fatal if already stopped."""
        proc = await asyncio.create_subprocess_exec(
            self._engine.binary,
            "kill",
            self._name,
            stdout=asproc.DEVNULL,
            stderr=asproc.DEVNULL,
        )
        await proc.wait()
        # Cleanup: remove stopped container (rm is a no-op on already-removed)
        proc2 = await asyncio.create_subprocess_exec(
            self._engine.binary,
            "rm",
            "-f",
            self._name,
            stdout=asproc.DEVNULL,
            stderr=asproc.DEVNULL,
        )
        await proc2.wait()

    async def copy_out(self, src: str, dst: str) -> None:
        """Copy file from container src path to local dst path."""
        proc = await asyncio.create_subprocess_exec(
            self._engine.binary,
            "cp",
            f"{self._name}:{src}",
            dst,
            stdout=asproc.DEVNULL,
            stderr=asproc.PIPE,
        )
        _, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"copy_out failed: {err.decode()}")

    async def wait(self) -> int:
        proc = await asyncio.create_subprocess_exec(
            self._engine.binary,
            "wait",
            self._name,
            stdout=asproc.PIPE,
            stderr=asproc.DEVNULL,
        )
        stdout, _ = await proc.communicate()
        try:
            return int(stdout.strip())
        except ValueError:
            return -1

    async def poll(self) -> int | None:
        proc = await asyncio.create_subprocess_exec(
            self._engine.binary,
            "inspect",
            "--format",
            "{{.State.ExitCode}}",
            self._name,
            stdout=asproc.PIPE,
            stderr=asproc.DEVNULL,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode != 0:
            return None
        try:
            return int(stdout.strip())
        except ValueError:
            return None


class LocalProvider:
    """SandboxProvider backed by local docker/podman."""

    name: str = "local"

    def __init__(self) -> None:
        self._engine: Engine = detect_engine()

    async def create(self, task: TaskSpec) -> LocalSandbox:
        """Start a detached container with PID1=sleep infinity."""
        container_name = f"aynilo_{task.task_id[:16]}_{uuid.uuid4().hex[:8]}"
        mounts = plan_mounts(list(task.inputs))
        mount_flags = _mount_flags(mounts)

        cmd = [
            self._engine.binary,
            "run",
            "-d",
            "--rm",
            "--name",
            container_name,
            "-w",
            "/work",
            *mount_flags,
            task.image,
            "sleep",
            "infinity",
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asproc.PIPE,
            stderr=asproc.PIPE,
        )
        _stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to start container: {stderr.decode()}")
        return LocalSandbox(engine=self._engine, name=container_name)


def _mount_flags(mounts: list[MountSpec]) -> list[str]:
    flags: list[str] = []
    for m in mounts:
        ro = ":ro" if m.read_only else ""
        flags += ["-v", f"{m.src}:{m.dst}{ro}"]
    return flags
