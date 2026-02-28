"""Provider parity test: same TaskSpec on local+Modal; canonicalize traces for diff.

Only timestamps, provider metadata, and sandbox IDs may differ.
Steps, actions, exit codes, and stdout/stderr must match.
"""

from __future__ import annotations

from typing import Any

import pytest

from contracts.trace import TraceSpec


def canonicalize_trace_for_diff(trace: TraceSpec) -> dict[str, Any]:
    """Remove non-deterministic fields before comparing traces across providers."""
    data = trace.model_dump(mode="json")
    data.pop("trace_id", None)
    data.pop("meta", None)  # provider/sandbox_id differ by design
    data.pop("run_id", None)  # run_id differs by test invocation
    # Zero out timestamps and state_hash (derived from run_id which differs)
    for step in data.get("steps", []):
        step["t"] = 0.0
        step["state_hash"] = "0" * 64  # normalize hash (derived from run_id)
    return data


@pytest.mark.live
@pytest.mark.anyio
async def test_provider_parity(skip_no_modal: None, skip_no_docker: None) -> None:
    """Live: same TaskSpec produces equivalent traces on both providers.

    Allowed deltas: timestamps, provider metadata, sandbox ids.
    Forbidden deltas: action ordering, stdout/stderr, exit code, status.
    """
    try:
        import sniffio

        backend = sniffio.current_async_library()
    except sniffio.AsyncLibraryNotFoundError:
        backend = "asyncio"

    if backend != "asyncio":
        pytest.skip(f"Modal asyncio-only, got {backend}")

    from contracts.task import TaskSpec
    from runtime.orchestrator import run_task
    from runtime.provider_factory import get_provider

    # Use a real digest-pinned image
    image = "docker.io/library/busybox@sha256:b3255e7dfbcd10cb367af0d409747d511aeb66dfac98cf30e97e87e4207dd76f"
    task = TaskSpec(
        name="parity-test",
        version="0.1.0",
        image=image,
        cmd=["echo", "hello-parity"],
        timeout_s=60,
    )

    local_provider = get_provider("local")
    modal_provider = get_provider("modal")

    local_result, local_trace = await run_task(local_provider, task, run_id="parity-local")
    modal_result, modal_trace = await run_task(modal_provider, task, run_id="parity-modal")

    # Canonicalize for comparison
    local_canonical = canonicalize_trace_for_diff(local_trace)
    modal_canonical = canonicalize_trace_for_diff(modal_trace)

    # Must match (steps, stdout, exit codes equal)
    assert local_canonical == modal_canonical
    assert local_result.status == modal_result.status
    assert local_result.exit_code == modal_result.exit_code


def test_canonicalize_trace_for_diff_removes_meta() -> None:
    """Unit: canonicalize removes trace_id, meta, and zeroes timestamps."""
    from contracts.trace import Step, TraceSpec

    trace = TraceSpec(
        run_id="r1",
        steps=[Step(t=1234567.0, state_hash="a" * 64, action={"cmd": ["echo"]}, stdout="ok\n")],
    )
    diff = canonicalize_trace_for_diff(trace)

    assert "trace_id" not in diff
    assert "meta" not in diff
    assert diff["steps"][0]["t"] == 0.0
    assert diff["steps"][0]["stdout"] == "ok\n"
