"""Trace assembly: turns process events into append-only TraceSpec steps.

Zero imports from modal/docker; provider modules emit raw events here.
"""

from __future__ import annotations

import time

from contracts.shared import TraceMeta
from contracts.trace import Step, TraceSpec


class TraceBuilder:
    """Assembles a TraceSpec incrementally from raw process events."""

    def __init__(self, run_id: str, provider: str, sandbox_id: str | None = None) -> None:
        self._run_id = run_id
        self._meta = TraceMeta(provider=provider, sandbox_id=sandbox_id, run_id=run_id)
        self._steps: list[Step] = []
        self._artifacts: list[str] = []
        self._cost: dict[str, float] = {}

    def append_step(
        self,
        *,
        state_hash: str,
        action: dict[str, object],
        stdout: str = "",
        stderr: str = "",
        reward: float = 0.0,
        tool: dict[str, object] | None = None,
        tokens_in: float = 0.0,
        tokens_out: float = 0.0,
        latency_s: float = 0.0,
    ) -> None:
        self._steps.append(
            Step(
                t=time.time(),
                state_hash=state_hash,
                action=action,
                tool=tool,
                stdout=stdout,
                stderr=stderr,
                reward=reward,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_s=latency_s,
            )
        )

    def set_sandbox_id(self, sandbox_id: str | None) -> None:
        """Attach provider-specific sandbox ID after creation."""
        self._meta = TraceMeta(
            provider=self._meta.provider,
            sandbox_id=sandbox_id,
            run_id=self._meta.run_id,
            extra=dict(self._meta.extra),
        )

    def set_cost(self, **kwargs: float) -> None:
        self._cost.update(kwargs)

    def set_artifacts(self, artifacts: list[str]) -> None:
        self._artifacts = list(artifacts)

    def build(self) -> TraceSpec:
        return TraceSpec(
            run_id=self._run_id,
            meta=self._meta,
            steps=list(self._steps),
            artifacts=list(self._artifacts),
            cost=dict(self._cost),
        )
