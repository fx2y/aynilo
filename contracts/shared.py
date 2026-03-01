"""Shared sub-models and enums reused across all top-level specs."""

from __future__ import annotations

from enum import StrEnum
from pathlib import PurePosixPath

from pydantic import Field, field_validator

from contracts.base import Model


def validate_artifact_name(name: str) -> str:
    """Reject path traversal and separators in artifact display names."""
    if not name:
        raise ValueError("artifact name must be non-empty")
    if name in {".", ".."}:
        raise ValueError(f"artifact name must not be dot-path: {name!r}")
    if "/" in name or "\\" in name:
        raise ValueError(f"artifact name must not contain path separators: {name!r}")
    if any(part == ".." for part in PurePosixPath(name).parts):
        raise ValueError(f"artifact name must not traverse directories: {name!r}")
    return name


class RunStatus(StrEnum):
    """Canonical run/step outcome statuses."""

    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    ERROR = "error"
    CANCELLED = "cancelled"


class ResourceSpec(Model):
    cpu: float = Field(default=1.0, gt=0, description="CPU units; must be positive")
    memory_mb: int = Field(default=512, gt=0, description="Memory in MiB; must be positive")
    gpu: int = Field(default=0, ge=0, description="GPU count; 0 = no GPU")


class MountSpec(Model):
    src: str  # host path or blob sha256
    dst: str  # container path
    read_only: bool = True


class ArtifactRef(Model):
    name: str
    sha256: str  # content-addressed digest
    size_bytes: int = 0

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return validate_artifact_name(value)


class BudgetSpec(Model):
    max_tokens: int = Field(default=0, ge=0, description="0 = unlimited")
    max_cost_usd: float = Field(default=0.0, ge=0.0, description="0.0 = unlimited")
    max_steps: int = Field(default=0, ge=0, description="0 = unlimited")


class TraceMeta(Model):
    provider: str = ""
    sandbox_id: str | None = None
    run_id: str = ""
    extra: dict[str, str] = Field(default_factory=dict)
