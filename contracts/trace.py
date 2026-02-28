"""TraceSpec v0.1: append-only trace envelope; opaque payloads only at edges."""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from contracts.base import Model, Versioned
from contracts.ids import cid_body
from contracts.shared import TraceMeta


class Step(Model):
    """Append-only step; opaque action/tool payloads at edges only."""

    t: float
    state_hash: str
    action: dict[str, Any]
    tool: dict[str, Any] | None = None
    stdout: str = ""
    stderr: str = ""
    reward: float = 0.0


class TraceSpec(Versioned):
    trace_id: str = ""
    run_id: str
    meta: TraceMeta = Field(default_factory=TraceMeta)
    steps: list[Step] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    cost: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _compute_cid(self) -> TraceSpec:
        if self.trace_id:
            return self
        data = self.model_dump(mode="json")
        new_id = cid_body(data, "trace_id", "schema_version")
        object.__setattr__(self, "trace_id", new_id)
        return self
