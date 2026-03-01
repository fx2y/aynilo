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
from collections.abc import AsyncIterator, Mapping

from contracts.shared import MountSpec, ResourceSpec
from contracts.task import TaskSpec
from runtime.abi import ProcessHandle, SandboxHandle
from runtime.assets import plan_mounts
from runtime.providers.common import DEFAULT_WORKDIR
from runtime.providers.local_engine import Engine, detect_engine
from runtime.streams import read_asyncio_stream


class LocalProcess:
    """Wraps an asyncio subprocess from 'engine exec'."""

    stdout: AsyncIterator[bytes]
    stderr: AsyncIterator[bytes]

    def __init__(self, proc: asyncio.subprocess.Process, timeout_s: int) -> None:
        self._proc = proc
        self._timeout_s = timeout_s
        self._timed_out = False
        self._timeout_task: asyncio.Task[None] | None = None
        if timeout_s > 0:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None:
                self._timeout_task = loop.create_task(self._kill_after_timeout())
        self.stdout = read_asyncio_stream(proc.stdout)
        self.stderr = read_asyncio_stream(proc.stderr)

    async def _kill_after_timeout(self) -> None:
        await asyncio.sleep(self._timeout_s)
        if self._proc.returncode is None:
            self._timed_out = True
            self._proc.kill()

    def _cancel_timeout_task(self) -> None:
        if self._timeout_task is not None and not self._timeout_task.done():
            self._timeout_task.cancel()
        self._timeout_task = None

    async def wait(self) -> int:
        try:
            code = await self._proc.wait()
        finally:
            self._cancel_timeout_task()
        if self._timed_out:
            return 124
        return code if code is not None else -1

    async def poll(self) -> int | None:
        code = self._proc.returncode
        if code is not None:
            self._cancel_timeout_task()
            if self._timed_out:
                return 124
        return code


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
        env: Mapping[str, str],
    ) -> ProcessHandle:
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
        return LocalProcess(proc, timeout_s=timeout_s)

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
            "{{.State.Running}} {{.State.ExitCode}}",
            self._name,
            stdout=asproc.PIPE,
            stderr=asproc.DEVNULL,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode != 0:
            return None
        parts = stdout.decode().strip().split()
        if len(parts) != 2:
            return None
        running, exit_code = parts
        if running.lower() == "true":
            return None
        try:
            return int(exit_code)
        except ValueError:
            return None


class LocalProvider:
    """SandboxProvider backed by local docker/podman."""

    name: str = "local"

    def __init__(self) -> None:
        self._engine: Engine = detect_engine()

    async def create(self, task: TaskSpec) -> SandboxHandle:
        """Start a detached container with PID1=sleep infinity."""
        container_name = f"aynilo_{task.task_id[:16]}_{uuid.uuid4().hex[:8]}"
        mounts = plan_mounts(list(task.inputs), list(task.mounts))
        mount_flags = _mount_flags(mounts)
        resource_flags = _resource_flags(task.resources, self._engine)

        cmd = [
            self._engine.binary,
            "run",
            "-d",
            "--rm",
            "--name",
            container_name,
            "-w",
            DEFAULT_WORKDIR,
            *resource_flags,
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


def _resource_flags(resources: ResourceSpec, engine: Engine) -> list[str]:
    flags: list[str] = []
    if resources.cpu > 0:
        flags += ["--cpus", str(resources.cpu)]
    if resources.memory_mb > 0:
        flags += ["--memory", f"{resources.memory_mb}m"]
    if resources.gpu > 0:
        if engine.binary != "docker":
            raise RuntimeError("GPU resources require docker backend")
        flags += ["--gpus", str(resources.gpu)]
    return flags
