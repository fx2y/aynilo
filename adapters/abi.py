"""Adapter ABI: DatasetAdapter protocol + AdapterOutput model."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from contracts.base import Model


class AdapterOutput(Model):
    """Result of a dataset adapter build pass."""

    tasks_written: int
    task_dirs: list[str]  # relative paths under out/


class DatasetAdapter(Protocol):
    """Convert an external benchmark into Terminal-Bench task dirs."""

    def build(self, src: Path, out: Path) -> AdapterOutput: ...
