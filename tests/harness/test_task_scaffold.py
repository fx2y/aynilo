"""Tests: task scaffold (task_new) + contract reconciliation (C7.W1.T1-3)."""

from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest

from harness.task_lint import run_task_tests
from harness.taskdir import validate_task_dir
from tools.task_new import _sanitize_name, scaffold_task

TEMPLATE_DIR = Path("tools/task_template")


class TestSanitizeName:
    def test_lowercase(self) -> None:
        assert _sanitize_name("MyTask") == "mytask"

    def test_spaces_to_hyphens(self) -> None:
        assert _sanitize_name("fix json parser") == "fix-json-parser"

    def test_underscores_to_hyphens(self) -> None:
        assert _sanitize_name("fix_json_parser") == "fix-json-parser"

    def test_strips_unsafe_chars(self) -> None:
        assert _sanitize_name("task@#1!") == "task1"

    def test_collapses_hyphens(self) -> None:
        assert _sanitize_name("a--b") == "a-b"


class TestScaffoldTask:
    def test_creates_canonical_tree(self, tmp_path: Path) -> None:
        dest = scaffold_task("my-task", tmp_path)
        assert (dest / "instruction.md").exists()
        assert (dest / "Dockerfile").exists()
        assert (dest / "docker-compose.yaml").exists()
        assert (dest / "task.yaml").exists()
        assert (dest / "tests" / "test.sh").exists()
        assert (dest / "oracle" / "run.sh").exists()
        assert (dest / "metadata.json").exists()

    def test_name_substitution_in_task_yaml(self, tmp_path: Path) -> None:
        dest = scaffold_task("my-task", tmp_path)
        content = (dest / "task.yaml").read_text()
        assert "my-task" in content
        assert "{{name}}" not in content

    def test_name_substitution_in_metadata(self, tmp_path: Path) -> None:
        dest = scaffold_task("my-task", tmp_path)
        data = json.loads((dest / "metadata.json").read_text())
        assert data["name"] == "my-task"

    def test_overwrite_guard(self, tmp_path: Path) -> None:
        scaffold_task("my-task", tmp_path)
        with pytest.raises(FileExistsError):
            scaffold_task("my-task", tmp_path)

    def test_force_overwrites(self, tmp_path: Path) -> None:
        scaffold_task("my-task", tmp_path)
        dest = scaffold_task("my-task", tmp_path, force=True)
        assert dest.exists()

    def test_sanitizes_name(self, tmp_path: Path) -> None:
        dest = scaffold_task("My Task", tmp_path)
        assert dest.name == "my-task"

    def test_invalid_name_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            scaffold_task("@#$", tmp_path)

    def test_shell_scripts_are_executable(self, tmp_path: Path) -> None:
        dest = scaffold_task("exec-test", tmp_path)
        for sh in [dest / "tests" / "test.sh", dest / "oracle" / "run.sh"]:
            assert sh.stat().st_mode & stat.S_IXUSR, f"{sh} is not executable"


class TestStrictContractDetection:
    """C7.W1.T3: validate_task_dir correctly detects strict vs legacy test entrypoint."""

    def test_has_strict_tests_when_tests_test_sh_present(self, tmp_path: Path) -> None:
        dest = scaffold_task("strict-task", tmp_path)
        td = validate_task_dir(dest)
        assert td.has_strict_tests

    def test_no_strict_tests_for_legacy_layout(self, tmp_path: Path) -> None:
        # Create minimal legacy layout (no tests/test.sh)
        for f in ["Dockerfile", "docker-compose.yaml", "task.yaml"]:
            (tmp_path / f).write_text("")
        (tmp_path / "tests").mkdir()
        (tmp_path / "run-tests.sh").write_text("#!/bin/bash\nexit 0\n")
        td = validate_task_dir(tmp_path)
        assert not td.has_strict_tests
        assert td.has_run_tests

    def test_run_task_tests_prefers_strict_over_legacy(self, tmp_path: Path) -> None:
        """tests/test.sh must be preferred over run-tests.sh."""
        # Both present: strict should win (pass), legacy would fail
        (tmp_path / "tests").mkdir()
        strict = tmp_path / "tests" / "test.sh"
        strict.write_text("#!/bin/bash\nset -euo pipefail\nexit 0\n")
        strict.chmod(strict.stat().st_mode | stat.S_IXUSR)
        legacy = tmp_path / "run-tests.sh"
        legacy.write_text("#!/bin/bash\nexit 1\n")  # would fail if chosen
        ok, _, _ = run_task_tests(tmp_path)
        assert ok, "strict tests/test.sh should be preferred and should pass"

    def test_run_task_tests_legacy_fallback(self, tmp_path: Path) -> None:
        """run-tests.sh used when tests/test.sh absent."""
        (tmp_path / "tests").mkdir()
        legacy = tmp_path / "run-tests.sh"
        legacy.write_text("#!/bin/bash\nexit 0\n")
        ok, _, _ = run_task_tests(tmp_path)
        assert ok

    def test_template_validates_as_taskdir(self, tmp_path: Path) -> None:
        """Scaffolded task must be recognized as valid by validate_task_dir."""
        dest = scaffold_task("validation-check", tmp_path)
        td = validate_task_dir(dest)
        # Template has 'tests' dir (required); valid modulo docker-compose presence
        # template creates docker-compose.yaml so it should be fully valid
        assert td.valid
        assert td.has_strict_tests
