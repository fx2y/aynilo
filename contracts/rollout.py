"""RolloutEpisode v0.1: typed episode/step models for RL trajectory storage.

Additive: standalone from TraceSpec; parallel contract for rollout data.
DoneReason is strict Literal enum; never overloaded with RunStatus.
Branches encoded as separate episodes with parent_episode_id pointer (C4.W3.T4).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from contracts.base import Model, Versioned

# Strict done_reason enum — never extend with infra error codes.
DoneReason = Literal["ok", "max_turns", "max_tokens", "timeout", "error"]


class RolloutStep(Model):
    """Single env step: obs/act/reward/done/info."""

    t: int  # 0-based step index
    obs: dict[str, Any] = Field(default_factory=dict)  # observation payload
    act: dict[str, Any] = Field(default_factory=dict)  # action payload
    reward: float = 0.0
    done: bool = False
    done_reason: DoneReason | None = None  # non-None only when done=True
    info: dict[str, Any] = Field(default_factory=dict)  # tokens/latency/cost counters


class RolloutEpisode(Versioned):
    """Complete rollout episode; branches as separate episodes with parent pointer."""

    episode_id: str = ""  # sha256 of JSONL bytes; filled by emitter
    ex_id: str  # stable example ID from ExampleRecord
    parent_episode_id: str = ""  # non-empty for retry/branch episodes (C4.W3.T4)
    steps: list[RolloutStep] = Field(default_factory=list)
    final_reward: float = 0.0
    done_reason: DoneReason | None = None
    info: dict[str, Any] = Field(default_factory=dict)  # rollout-level counters
