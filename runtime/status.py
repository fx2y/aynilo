"""Canonical runtime status mapping; shared across all providers."""

from __future__ import annotations

from contracts.shared import RunStatus


def normalize_exit(exit_code: int, *, timed_out: bool = False) -> RunStatus:
    """Map raw exit code + timeout flag to canonical RunStatus.

    Never infers success from empty stderr; status is always explicit.
    """
    if timed_out:
        return RunStatus.TIMEOUT
    if exit_code == 0:
        return RunStatus.SUCCESS
    if exit_code < 0:
        return RunStatus.CANCELLED  # killed by signal
    return RunStatus.FAILURE
