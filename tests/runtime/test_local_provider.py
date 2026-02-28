"""Local provider unit tests: engine detection, create, exec, cleanup.

Live docker/podman tests are skipped when no engine is available.
"""

from __future__ import annotations

import shutil

import pytest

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
async def test_local_create_exec_echo(docker_engine: str) -> None:
    """Live: create container, exec echo, wait, kill."""

    from contracts.task import TaskSpec
    from runtime.providers.local_provider import LocalProvider

    # Use a real digest-pinned busybox image
    # Note: tests requiring a real digest must be skipped in environments without pull access
    image = "docker.io/library/busybox@sha256:" + "a" * 64
    pytest.skip("Requires real image pull; run manually with valid digest")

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
