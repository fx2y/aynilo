"""ResultSpec v0.1: exit_code, status, metrics, pointers to trace/artifacts."""

from __future__ import annotations

from pydantic import Field

from contracts.base import Versioned
from contracts.shared import RunStatus


class ResultSpec(Versioned):
    run_id: str
    task_id: str
    exit_code: int
    status: RunStatus
    metrics: dict[str, float] = Field(default_factory=dict)
    trace_id: str = ""  # pointer to committed TraceSpec
    artifact_refs: list[str] = Field(default_factory=list)
    error: str = ""  # human message on ERROR/TIMEOUT status
