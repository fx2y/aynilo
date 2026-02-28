"""YAML edge: load taskset.yaml -> TaskSetSpec. YAML parsing lives here, not in contracts/."""

from __future__ import annotations

from pathlib import Path

import yaml

from contracts.taskset import TaskSetSpec


def load_taskset(path: Path) -> TaskSetSpec:
    """Parse taskset YAML and validate into TaskSetSpec."""
    data: object = yaml.safe_load(path.read_text())
    return TaskSetSpec.model_validate(data)
