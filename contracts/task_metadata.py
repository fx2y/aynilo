"""TaskMetadata: typed metadata contract for Harbor tasks (C7.W1.T5).

Schema fields cover quality-gate params and registry linkage.
Additive evolution only: new fields must have defaults.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from contracts.base import Model


class MetricDef(Model):
    """Single metric definition for registry linkage."""

    name: str
    type: Literal["mean", "sum", "max", "min", "last"] = "mean"
    field: str  # key in per-step result dict


class QualityGate(Model):
    """Task quality acceptance thresholds (C7.W2.T2-3)."""

    flake_runs: int = Field(default=5, ge=1, le=100)
    max_seconds: float = Field(default=120.0, gt=0.0)
    max_memory_mb: float = Field(default=512.0, gt=0.0)


class TaskMetadata(Model):
    """Canonical metadata for a Harbor task directory.

    Validated at `task check` time and during registry add.
    Backcompat: all fields beyond name/version have safe defaults.
    """

    name: str
    version: str = "0.1"
    description: str = ""
    metrics: tuple[MetricDef, ...] = (MetricDef(name="pass_rate", type="mean", field="pass"),)
    quality_gate: QualityGate = Field(default_factory=QualityGate)


def load_task_metadata(path: Path) -> TaskMetadata:
    """Load and validate metadata.json from task directory or direct path.

    Raises FileNotFoundError if metadata.json absent.
    Raises pydantic.ValidationError on schema mismatch (fail-closed).
    """
    p = path if isinstance(path, Path) else Path(path)
    meta_path = p / "metadata.json" if p.is_dir() else p
    if not meta_path.exists():
        raise FileNotFoundError(f"metadata.json not found: {meta_path}")
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    return TaskMetadata.model_validate(data)
