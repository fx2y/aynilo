"""pytest fixtures, markers, and skip helpers for runtime tests."""

from __future__ import annotations

import os
import shutil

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
        return token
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
