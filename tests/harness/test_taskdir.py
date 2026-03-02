"""Tests: task directory validation (no Docker required)."""

from __future__ import annotations

from pathlib import Path

import pytest

from harness.task_manifest import REQUIRED, TaskManifest
from harness.taskdir import TaskDir, validate_task_dir

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tasks"


class TestTaskManifest:
    def test_required_contains_expected(self) -> None:
        assert "Dockerfile" in REQUIRED
        assert "docker-compose.yaml" in REQUIRED
        assert "task.yaml" in REQUIRED
        assert "tests" in REQUIRED

    def test_manifest_model_frozen(self) -> None:
        from pydantic import ValidationError

        m = TaskManifest()
        with pytest.raises(ValidationError):
            m.required = ()  # type: ignore[misc]


class TestValidateTaskDirSmoke:
    def test_smoke_ok_valid(self) -> None:
        td = validate_task_dir(FIXTURES / "smoke_ok")
        assert td.valid
        assert td.missing == ()
        assert td.has_solution
        assert td.has_run_tests

    def test_missing_task_yaml(self) -> None:
        td = validate_task_dir(FIXTURES / "missing_task_yaml")
        assert not td.valid
        assert "task.yaml" in td.missing

    def test_oracle_fails_valid_manifest(self) -> None:
        td = validate_task_dir(FIXTURES / "oracle_fails")
        assert td.valid
        assert td.has_solution

    def test_missing_all_required(self, tmp_path: Path) -> None:
        td = validate_task_dir(tmp_path)
        assert not td.valid
        assert set(td.missing) == REQUIRED

    def test_missing_reports_sorted(self, tmp_path: Path) -> None:
        td = validate_task_dir(tmp_path)
        assert list(td.missing) == sorted(td.missing)

    def test_root_stored_as_str(self) -> None:
        td = validate_task_dir(FIXTURES / "smoke_ok")
        assert isinstance(td.root, str)

    def test_has_solution_false_without_file(self, tmp_path: Path) -> None:
        td = validate_task_dir(tmp_path)
        assert not td.has_solution

    def test_has_run_tests_false_without_file(self, tmp_path: Path) -> None:
        td = validate_task_dir(tmp_path)
        assert not td.has_run_tests


class TestTaskDirModel:
    def test_taskdir_is_frozen(self) -> None:
        from pydantic import ValidationError

        td = TaskDir(
            root="/x",
            missing=(),
            valid=True,
            has_solution=False,
            has_run_tests=False,
            has_strict_tests=False,
        )
        with pytest.raises(ValidationError):
            td.valid = False  # type: ignore[misc]
