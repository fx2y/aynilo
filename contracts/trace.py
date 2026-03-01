"""TraceSpec v0.1: append-only trace envelope; opaque payloads only at edges."""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from contracts.base import Model, Versioned
from contracts.ids import ensure_cid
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
    judge: dict[str, Any] | None = None  # judge verdict payload (C3 additive)
    # Cost/latency instrumentation (C4.W3.T3): all default 0.0 — no null paths.
    tokens_in: float = 0.0
    tokens_out: float = 0.0
    latency_s: float = 0.0
    # Observable state (C4.K5): all visible; reward cannot depend on hidden state.
    obs: dict[str, Any] = Field(default_factory=dict)
    done: bool = False
    done_reason: str = ""
    info: dict[str, Any] = Field(default_factory=dict)


class TraceSpec(Versioned):
    trace_id: str = ""
    run_id: str
    meta: TraceMeta = Field(default_factory=TraceMeta)
    steps: list[Step] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    cost: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _compute_cid(self) -> TraceSpec:
        data = self.model_dump(mode="json")
        object.__setattr__(self, "trace_id", ensure_cid(data, "trace_id", "schema_version"))
        return self
