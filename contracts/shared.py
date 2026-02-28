"""Shared sub-models and enums reused across all top-level specs."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from contracts.base import Model


class RunStatus(StrEnum):
    """Canonical run/step outcome statuses."""

    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    ERROR = "error"
    CANCELLED = "cancelled"


class ResourceSpec(Model):
    cpu: float = 1.0
    memory_mb: int = 512
    gpu: int = 0


class MountSpec(Model):
    src: str  # host path or blob sha256
    dst: str  # container path
    read_only: bool = True


class ArtifactRef(Model):
    name: str
    sha256: str  # content-addressed digest
    size_bytes: int = 0


class BudgetSpec(Model):
    max_tokens: int = 0  # 0 = unlimited
    max_cost_usd: float = 0.0
    max_steps: int = 0


class TraceMeta(Model):
    provider: str = ""
    sandbox_id: str | None = None
    run_id: str = ""
    extra: dict[str, str] = Field(default_factory=dict)
