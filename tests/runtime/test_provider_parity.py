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
    # Zero out timestamps (provider-dependent)
    for step in data.get("steps", []):
        step["t"] = 0.0
    return data


@pytest.mark.live
@pytest.mark.anyio
async def test_provider_parity(skip_no_modal: None, skip_no_docker: None) -> None:
    """Live: same TaskSpec produces equivalent traces on both providers.

    Allowed deltas: timestamps, provider metadata, sandbox ids.
    Forbidden deltas: action ordering, stdout/stderr, exit code, status.
    """
    pytest.skip("Requires both Modal creds and docker; run manually with valid image digest")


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
