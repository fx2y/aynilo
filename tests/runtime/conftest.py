"""pytest fixtures, markers, and skip helpers for runtime tests."""

from __future__ import annotations

import os
import shutil
from collections.abc import AsyncIterator

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "live: requires live infra (docker/modal)")
    config.addinivalue_line("markers", "modal: requires Modal credentials")
    config.addinivalue_line("markers", "docker: requires docker or podman")


@pytest.fixture(scope="session")
def docker_engine() -> str:
    """Return docker binary name or skip if unavailable."""
    for binary in ("docker", "podman"):
        if shutil.which(binary):
            return binary
    pytest.skip("No docker/podman engine found")


@pytest.fixture(scope="session")
def modal_available() -> bool:
    """Return True if Modal creds are present; skip live tests if not."""
    try:
        import modal  # noqa: F401

        token = os.environ.get("MODAL_TOKEN_ID") or os.environ.get("MODAL_TOKEN_SECRET")
        return bool(token)
    except ImportError:
        return False


@pytest.fixture
def skip_no_modal(modal_available: bool) -> None:
    if not modal_available:
        pytest.skip("Modal credentials not available")


@pytest.fixture
def skip_no_docker(docker_engine: str) -> None:
    pass  # docker_engine already skips if absent


# Factory fixture: provides a minimal TaskSpec for testing
@pytest.fixture
def echo_task() -> object:
    from contracts.task import TaskSpec

    return TaskSpec(
        name="echo-test",
        version="0.1.0",
        image="docker.io/library/busybox@sha256:"
        + "a" * 64,  # placeholder; tests override if needed
        cmd=["echo", "ok"],
        timeout_s=30,
    )


# ---------------------------------------------------------------------------
# Shared mock sandbox / process / provider — reuse across unit tests
# ---------------------------------------------------------------------------


class MockProcess:
    """Minimal ProcessHandle mock; configurable stdout/stderr/exit_code."""

    def __init__(self, stdout: bytes = b"ok\n", stderr: bytes = b"", exit_code: int = 0) -> None:
        self._out = stdout
        self._err = stderr
        self._code = exit_code
        self.stdout: AsyncIterator[bytes] = self._gen(stdout)
        self.stderr: AsyncIterator[bytes] = self._gen(stderr)

    @staticmethod
    async def _gen(data: bytes) -> AsyncIterator[bytes]:  # type: ignore[misc]
        yield data

    async def wait(self) -> int:
        return self._code

    async def poll(self) -> int | None:
        return self._code


class MockSandbox:
    """Minimal SandboxHandle mock; delegates to MockProcess."""

    def __init__(
        self,
        stdout: bytes = b"ok\n",
        stderr: bytes = b"",
        exit_code: int = 0,
        object_id: str | None = "mock-sandbox-id",
    ) -> None:
        self._process_kwargs = {"stdout": stdout, "stderr": stderr, "exit_code": exit_code}
        self.object_id = object_id

    async def exec(self, cmd: list[str], timeout_s: int, env: dict[str, str]) -> MockProcess:
        return MockProcess(**self._process_kwargs)  # type: ignore[arg-type]

    async def terminate(self) -> None:
        pass

    async def copy_out(self, src: str, dst: str) -> None:
        pass

    async def wait(self) -> int:
        return self._process_kwargs["exit_code"]  # type: ignore[return-value]

    async def poll(self) -> int | None:
        return self._process_kwargs["exit_code"]  # type: ignore[return-value]


class MockProvider:
    """Minimal SandboxProvider mock; creates MockSandbox instances."""

    def __init__(self, name: str = "mock", **sandbox_kwargs: object) -> None:
        self.name = name
        self._sandbox_kwargs = sandbox_kwargs

    async def create(self, task: object) -> MockSandbox:
        return MockSandbox(**self._sandbox_kwargs)  # type: ignore[arg-type]
