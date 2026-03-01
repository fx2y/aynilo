"""Local provider unit tests: engine detection, create, exec, cleanup.

Live docker/podman tests are skipped when no engine is available.
"""

from __future__ import annotations

import asyncio
import shutil

import pytest

from contracts.shared import ResourceSpec
from runtime.providers.local_engine import Engine, detect_engine


class TestEngineDetect:
    def test_detect_returns_engine(self) -> None:
        """detect_engine() finds docker or podman on any CI with containers."""
        binary = shutil.which("docker") or shutil.which("podman")
        if not binary:
            pytest.skip("No container engine available")
        engine = detect_engine()
        assert isinstance(engine, Engine)
        assert engine.binary in ("docker", "podman")

    def test_detect_memoized(self) -> None:
        """Second call returns same instance (lru_cache)."""
        binary = shutil.which("docker") or shutil.which("podman")
        if not binary:
            pytest.skip("No container engine available")
        e1 = detect_engine()
        e2 = detect_engine()
        assert e1 is e2


@pytest.mark.live
@pytest.mark.docker
@pytest.mark.anyio
async def test_local_create_exec_echo(docker_engine: str, require_asyncio: None) -> None:
    """Live: create container, exec echo, wait, kill (asyncio-only; trio skips)."""
    from contracts.task import TaskSpec
    from runtime.providers.local_provider import LocalProvider

    # Digest-pinned busybox image (verified available on system)
    image = "docker.io/library/busybox@sha256:b3255e7dfbcd10cb367af0d409747d511aeb66dfac98cf30e97e87e4207dd76f"

    provider = LocalProvider()
    task = TaskSpec(name="echo-live", version="0.1.0", image=image, cmd=["echo", "hello"])
    sbx = await provider.create(task)
    proc = await sbx.exec(["echo", "hello"], timeout_s=10, env={})
    out: list[bytes] = []
    async for chunk in proc.stdout:
        out.append(chunk)
    code = await proc.wait()
    await sbx.terminate()
    assert code == 0
    assert b"hello" in b"".join(out)


@pytest.mark.parametrize("engine_name", ["docker", "podman"])
def test_engine_name_property(engine_name: str) -> None:
    engine = Engine(binary=engine_name)
    assert engine.name == engine_name


@pytest.mark.anyio
async def test_local_poll_returns_none_while_running(monkeypatch: pytest.MonkeyPatch) -> None:
    from runtime.providers import local_provider

    class _Proc:
        returncode = 0

        async def communicate(self) -> tuple[bytes, bytes]:
            return b"true 0\n", b""

    async def _fake_create_subprocess_exec(*args: object, **kwargs: object) -> _Proc:
        return _Proc()

    monkeypatch.setattr(
        "runtime.providers.local_provider.asyncio.create_subprocess_exec",
        _fake_create_subprocess_exec,
    )
    sandbox = local_provider.LocalSandbox(Engine(binary="docker"), "cid")
    assert await sandbox.poll() is None


@pytest.mark.anyio
async def test_local_poll_returns_exit_code_when_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    from runtime.providers import local_provider

    class _Proc:
        returncode = 0

        async def communicate(self) -> tuple[bytes, bytes]:
            return b"false 7\n", b""

    async def _fake_create_subprocess_exec(*args: object, **kwargs: object) -> _Proc:
        return _Proc()

    monkeypatch.setattr(
        "runtime.providers.local_provider.asyncio.create_subprocess_exec",
        _fake_create_subprocess_exec,
    )
    sandbox = local_provider.LocalSandbox(Engine(binary="docker"), "cid")
    assert await sandbox.poll() == 7


def test_resource_flags_include_cpu_memory_and_gpu_for_docker() -> None:
    from runtime.providers.local_provider import _resource_flags

    flags = _resource_flags(ResourceSpec(cpu=2.5, memory_mb=1024, gpu=1), Engine(binary="docker"))
    assert flags == ["--cpus", "2.5", "--memory", "1024m", "--gpus", "1"]


def test_resource_flags_reject_gpu_on_podman() -> None:
    from runtime.providers.local_provider import _resource_flags

    with pytest.raises(RuntimeError, match="docker backend"):
        _resource_flags(ResourceSpec(gpu=1), Engine(binary="podman"))


@pytest.mark.anyio
async def test_local_process_timeout_returns_124(require_asyncio: None) -> None:
    from runtime.providers.local_provider import LocalProcess

    class _Proc:
        def __init__(self) -> None:
            self.returncode: int | None = None
            self.stdout = None
            self.stderr = None
            self.killed = False

        async def wait(self) -> int:
            while self.returncode is None:
                await asyncio.sleep(0.01)
            return self.returncode

        def kill(self) -> None:
            self.killed = True
            self.returncode = -9

    proc = _Proc()
    local = LocalProcess(proc, timeout_s=1)  # type: ignore[arg-type]
    code = await local.wait()
    assert code == 124
    assert proc.killed


@pytest.mark.anyio
async def test_local_process_fast_exit_not_marked_timeout(require_asyncio: None) -> None:
    from runtime.providers.local_provider import LocalProcess

    class _Proc:
        def __init__(self) -> None:
            self.returncode: int | None = None
            self.stdout = None
            self.stderr = None

        async def wait(self) -> int:
            await asyncio.sleep(0.01)
            self.returncode = 0
            return 0

        def kill(self) -> None:
            self.returncode = -9

    proc = _Proc()
    local = LocalProcess(proc, timeout_s=5)  # type: ignore[arg-type]
    code = await local.wait()
    assert code == 0
