"""DatasetRegistry: typed contract for Harbor task dataset registries (C7.W3.T1).

Registry = versioned list of tasks + their metrics definitions.
Validates at parse time; additive schema evolution (new fields must have defaults).
Exported to schemas/DatasetRegistry.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import Field, model_validator

from contracts.base import Model
from contracts.task_metadata import MetricDef


class DatasetRegistryEntry(Model):
    """One dataset entry: name@version, tasks, metrics."""

    name: str
    version: str = "1.0"
    tasks: list[str] = Field(default_factory=list, description="Relative task paths")
    metrics: list[MetricDef] = Field(
        default_factory=lambda: [MetricDef(name="pass_rate", type="mean", field="pass")]
    )

    @model_validator(mode="after")
    def _no_dup_tasks(self) -> DatasetRegistryEntry:
        seen: set[str] = set()
        for t in self.tasks:
            if t in seen:
                raise ValueError(f"duplicate task in registry entry: {t!r}")
            seen.add(t)
        return self

    @property
    def ref(self) -> str:
        """Canonical dataset_ref string for Harbor CLI."""
        return f"{self.name}@{self.version}"


class DatasetRegistry(Model):
    """Top-level registry file: list of dataset entries.

    Single file may contain multiple datasets (e.g., research + production).
    Entry names must be unique within a registry file.
    """

    entries: list[DatasetRegistryEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _no_dup_names(self) -> DatasetRegistry:
        seen: set[str] = set()
        for e in self.entries:
            if e.name in seen:
                raise ValueError(f"duplicate dataset name in registry: {e.name!r}")
            seen.add(e.name)
        return self

    def get_entry(self, name: str) -> DatasetRegistryEntry | None:
        """Look up entry by name; None if absent."""
        for e in self.entries:
            if e.name == name:
                return e
        return None


def load_registry(path: Path) -> DatasetRegistry:
    """Load and validate registry JSON; fail-closed on schema mismatch.

    Accepts both single-entry dict (legacy) and {entries:[...]} list form.
    """
    p = path if isinstance(path, Path) else Path(path)
    if not p.exists():
        raise FileNotFoundError(f"registry not found: {p}")
    raw = json.loads(p.read_text(encoding="utf-8"))
    # Normalise legacy single-entry form
    if isinstance(raw, dict) and "entries" not in raw and "name" in raw:
        raw = {"entries": [raw]}
    elif isinstance(raw, list):
        raw = {"entries": raw}
    return DatasetRegistry.model_validate(raw)


def save_registry(registry: DatasetRegistry, path: Path) -> None:
    """Write registry to disk as deterministic sorted JSON."""
    data = registry.model_dump(mode="json")
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
