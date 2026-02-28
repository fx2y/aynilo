"""pytest fixtures, markers, and skip helpers for runtime tests."""

from __future__ import annotations

import importlib
import os
import shutil
import tomllib
from collections.abc import AsyncIterator, Mapping
from pathlib import Path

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


def _modal_creds_available() -> bool:
    """Detect Modal credentials from env vars or ~/.modal.toml active profile."""
    if os.environ.get("MODAL_TOKEN_ID") and os.environ.get("MODAL_TOKEN_SECRET"):
        return True
    toml_path = Path.home() / ".modal.toml"
    if not toml_path.exists():
        return False
    try:
        with toml_path.open("rb") as f:
            data = tomllib.load(f)
        return any(
            isinstance(profile, dict) and profile.get("active") and profile.get("token_id")
            for profile in data.values()
        )
    except Exception:
        return False


def _modal_package_available() -> bool:
    """Return True when the Modal SDK can be imported in the active env."""
    try:
        importlib.import_module("modal")
    except ImportError:
        return False
    return True


def _modal_skip_reason() -> str | None:
    """Return explicit Modal preflight failure text, else None."""
    if not _modal_package_available():
        return "Modal package not installed; run `uv sync --locked`"
    if not _modal_creds_available():
        return "Modal credentials not available"
    return None


@pytest.fixture(scope="session")
def modal_skip_reason() -> str | None:
    return _modal_skip_reason()


@pytest.fixture(scope="session")
def modal_available(modal_skip_reason: str | None) -> bool:
    """Return True if Modal is installed and creds available (env or ~/.modal.toml)."""
    return modal_skip_reason is None


@pytest.fixture
def skip_no_modal(modal_skip_reason: str | None) -> None:
    if modal_skip_reason is not None:
        pytest.skip(modal_skip_reason)


@pytest.fixture
def skip_no_docker(docker_engine: str) -> None:
    pass  # docker_engine already skips if absent


@pytest.fixture
def require_asyncio(anyio_backend: str) -> None:
    """Skip test when running under a non-asyncio anyio backend.

    Use as fixture dep on tests that shell out via asyncio.create_subprocess_exec
    or use Modal gRPC (both asyncio-only).
    """
    if anyio_backend != "asyncio":
        pytest.skip(f"asyncio backend required, got {anyio_backend}")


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
    async def _gen(data: bytes) -> AsyncIterator[bytes]:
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
        copy_out_files: dict[str, bytes] | None = None,
        exec_error: Exception | None = None,
    ) -> None:
        self._process_kwargs = {"stdout": stdout, "stderr": stderr, "exit_code": exit_code}
        self._copy_out_files = dict(copy_out_files or {})
        self._exec_error = exec_error
        self.object_id = object_id

    async def exec(self, cmd: list[str], timeout_s: int, env: Mapping[str, str]) -> MockProcess:
        if self._exec_error is not None:
            raise self._exec_error
        return MockProcess(**self._process_kwargs)  # type: ignore[arg-type]

    async def terminate(self) -> None:
        pass

    async def copy_out(self, src: str, dst: str) -> None:
        if src not in self._copy_out_files:
            raise FileNotFoundError(src)
        target = Path(dst)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._copy_out_files[src])

    async def wait(self) -> int:
        return self._process_kwargs["exit_code"]  # type: ignore[return-value]

    async def poll(self) -> int | None:
        return self._process_kwargs["exit_code"]  # type: ignore[return-value]


class MockProvider:
    """Minimal SandboxProvider mock; creates MockSandbox instances."""

    def __init__(
        self,
        name: str = "mock",
        create_error: Exception | None = None,
        **sandbox_kwargs: object,
    ) -> None:
        self.name = name
        self._create_error = create_error
        self._sandbox_kwargs = sandbox_kwargs

    async def create(self, task: object) -> MockSandbox:
        if self._create_error is not None:
            raise self._create_error
        return MockSandbox(**self._sandbox_kwargs)  # type: ignore[arg-type]
