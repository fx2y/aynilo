"""Tests: TaskMetadata contract (C7.W1.T5)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from contracts.task_metadata import (
    MetricDef,
    QualityGate,
    TaskMetadata,
    load_task_metadata,
)


class TestTaskMetadata:
    def test_minimal_valid(self) -> None:
        m = TaskMetadata(name="my-task")
        assert m.name == "my-task"
        assert m.version == "0.1"
        assert m.description == ""

    def test_default_metrics(self) -> None:
        m = TaskMetadata(name="t")
        assert len(m.metrics) == 1
        assert m.metrics[0].name == "pass_rate"
        assert m.metrics[0].type == "mean"

    def test_default_quality_gate(self) -> None:
        m = TaskMetadata(name="t")
        assert m.quality_gate.flake_runs == 5
        assert m.quality_gate.max_seconds == 120.0
        assert m.quality_gate.max_memory_mb == 512.0

    def test_custom_quality_gate(self) -> None:
        m = TaskMetadata(name="t", quality_gate=QualityGate(flake_runs=20, max_seconds=60.0))
        assert m.quality_gate.flake_runs == 20
        assert m.quality_gate.max_seconds == 60.0

    def test_frozen_immutable(self) -> None:
        from pydantic import ValidationError

        m = TaskMetadata(name="t")
        with pytest.raises(ValidationError):
            m.name = "other"  # type: ignore[misc]

    def test_quality_gate_flake_runs_bounds(self) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            QualityGate(flake_runs=0)
        with pytest.raises(ValidationError):
            QualityGate(flake_runs=101)

    def test_quality_gate_max_seconds_positive(self) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            QualityGate(max_seconds=0.0)

    def test_metric_def_valid(self) -> None:
        m = MetricDef(name="cost_usd", type="sum", field="cost_usd")
        assert m.type == "sum"

    def test_metric_def_invalid_type(self) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            MetricDef(name="x", type="median", field="x")  # type: ignore[arg-type]


class TestLoadTaskMetadata:
    def test_loads_from_dir(self, tmp_path: Path) -> None:
        (tmp_path / "metadata.json").write_text(
            json.dumps({"name": "test-task", "version": "0.2"}), encoding="utf-8"
        )
        m = load_task_metadata(tmp_path)
        assert m.name == "test-task"
        assert m.version == "0.2"

    def test_loads_from_direct_path(self, tmp_path: Path) -> None:
        p = tmp_path / "metadata.json"
        p.write_text(json.dumps({"name": "t"}), encoding="utf-8")
        m = load_task_metadata(p)
        assert m.name == "t"

    def test_raises_file_not_found(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            load_task_metadata(tmp_path)

    def test_raises_on_invalid_schema(self, tmp_path: Path) -> None:
        from pydantic import ValidationError

        (tmp_path / "metadata.json").write_text(
            json.dumps({"version": "0.1"}),
            encoding="utf-8",  # missing 'name'
        )
        with pytest.raises(ValidationError):
            load_task_metadata(tmp_path)

    def test_additive_backcompat(self, tmp_path: Path) -> None:
        """Old metadata.json with only name/version still validates."""
        (tmp_path / "metadata.json").write_text(
            json.dumps({"name": "legacy", "version": "0.1"}), encoding="utf-8"
        )
        m = load_task_metadata(tmp_path)
        assert m.quality_gate.flake_runs == 5  # default still applies
