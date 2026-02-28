"""Tests: DatasetAdapter protocol ABI + AdapterOutput model."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from adapters.abi import AdapterOutput, DatasetAdapter


class _ConcreteAdapter:
    """Minimal concrete adapter satisfying DatasetAdapter protocol."""

    def build(self, src: Path, out: Path) -> AdapterOutput:
        return AdapterOutput(tasks_written=1, task_dirs=["task_a"])


class TestAdapterOutput:
    def test_fields_accessible(self) -> None:
        ao = AdapterOutput(tasks_written=3, task_dirs=["a", "b", "c"])
        assert ao.tasks_written == 3
        assert ao.task_dirs == ["a", "b", "c"]

    def test_frozen(self) -> None:
        ao = AdapterOutput(tasks_written=0, task_dirs=[])
        with pytest.raises(ValidationError):
            ao.tasks_written = 1  # type: ignore[misc]

    def test_extra_forbidden(self) -> None:
        with pytest.raises(ValidationError):
            AdapterOutput.model_validate({"tasks_written": 1, "task_dirs": [], "bogus": True})

    def test_zero_tasks_allowed(self) -> None:
        ao = AdapterOutput(tasks_written=0, task_dirs=[])
        assert ao.tasks_written == 0
        assert ao.task_dirs == []


class TestDatasetAdapterProtocol:
    def test_concrete_satisfies_protocol(self) -> None:
        adapter = _ConcreteAdapter()
        assert isinstance(adapter, DatasetAdapter)

    def test_build_returns_adapter_output(self, tmp_path: Path) -> None:
        adapter = _ConcreteAdapter()
        result = adapter.build(src=tmp_path / "src", out=tmp_path / "out")
        assert isinstance(result, AdapterOutput)
        assert result.tasks_written == 1

    def test_object_without_build_fails_protocol(self) -> None:
        class _NoBuild:
            pass

        assert not isinstance(_NoBuild(), DatasetAdapter)
