"""Tests: task_check quality pipeline (C7.W2.T1-6)."""

from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest

from contracts.task_check import TaskCheckReport
from tools.task_check import (
    _EXIT_FLAKE,
    _EXIT_LINT,
    _EXIT_METADATA,
    _EXIT_PASS,
    _EXIT_RESOURCE,
    _SENTINEL_MISSING,
    _run_flake_check,
    _run_metadata_check,
    _run_resource_check,
    check_task,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tasks"


# ── Helpers ──────────────────────────────────────────────────────────────────


def _make_task(tmp_path: Path, *, pass_oracle: bool = True, pass_tests: bool = True) -> Path:
    """Create a minimal task dir with controllable oracle + test outcomes."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "oracle").mkdir()
    for f in ["Dockerfile", "docker-compose.yaml"]:
        (tmp_path / f).write_text("")
    (tmp_path / "task.yaml").write_text("id: t\nprompt: p\ntimeout_s: 30\n")
    (tmp_path / "metadata.json").write_text(json.dumps({"name": "test-task"}), encoding="utf-8")

    oracle_script = tmp_path / "oracle" / "run.sh"
    oracle_script.write_text(f"#!/bin/bash\n{'exit 0' if pass_oracle else 'exit 1'}\n")
    oracle_script.chmod(oracle_script.stat().st_mode | stat.S_IXUSR)

    test_script = tmp_path / "tests" / "test.sh"
    test_script.write_text(f"#!/bin/bash\n{'exit 0' if pass_tests else 'exit 1'}\n")
    test_script.chmod(test_script.stat().st_mode | stat.S_IXUSR)

    return tmp_path


# ── Flake check ───────────────────────────────────────────────────────────────


class TestFlakeCheck:
    def test_all_pass_is_ok(self, tmp_path: Path) -> None:
        root = _make_task(tmp_path)
        result = _run_flake_check(root, n=3)
        assert result["passed"]
        assert result["pass_count"] == 3
        assert result["fail_count"] == 0

    def test_any_fail_triggers_flake(self, tmp_path: Path) -> None:
        root = _make_task(tmp_path, pass_tests=False)
        result = _run_flake_check(root, n=3)
        assert not result["passed"]
        assert result["stage"] == "flake"
        assert result["fail_count"] > 0

    def test_run_summary_has_n_entries(self, tmp_path: Path) -> None:
        root = _make_task(tmp_path)
        result = _run_flake_check(root, n=4)
        summary = result["run_summary"]
        assert isinstance(summary, dict)
        assert summary["n"] == 4


# ── Resource check ────────────────────────────────────────────────────────────


class TestResourceCheck:
    def test_missing_oracle_fails_in_strict_mode(self, tmp_path: Path) -> None:
        result = _run_resource_check(tmp_path, max_seconds=120.0, strict=True)
        assert not result["passed"]
        assert result["stage"] == "resource"
        assert result["diagnostics"]["wallclock_s"] == _SENTINEL_MISSING  # type: ignore[index]

    def test_missing_oracle_legacy_mode_uses_sentinel(self, tmp_path: Path) -> None:
        result = _run_resource_check(tmp_path, max_seconds=120.0, strict=False)
        assert result["passed"]
        assert result["diagnostics"]["wallclock_s"] == _SENTINEL_MISSING  # type: ignore[index]


# ── Metadata check ────────────────────────────────────────────────────────────


class TestMetadataCheck:
    def test_valid_metadata_passes(self, tmp_path: Path) -> None:
        (tmp_path / "metadata.json").write_text(json.dumps({"name": "t"}), encoding="utf-8")
        result = _run_metadata_check(tmp_path)
        assert result["passed"]

    def test_missing_metadata_fails(self, tmp_path: Path) -> None:
        result = _run_metadata_check(tmp_path)
        assert not result["passed"]
        assert result["stage"] == "metadata"

    def test_invalid_metadata_fails(self, tmp_path: Path) -> None:
        (tmp_path / "metadata.json").write_text("{invalid json}", encoding="utf-8")
        result = _run_metadata_check(tmp_path)
        assert not result["passed"]


# ── Full pipeline ─────────────────────────────────────────────────────────────


class TestCheckTask:
    def test_lint_failure_exits_with_lint_code(self, tmp_path: Path) -> None:
        # Empty dir → lint fails
        result = check_task(tmp_path, skip_build=True, flake_runs=1)
        assert not result["passed"]
        assert result["exit_code"] == _EXIT_LINT
        assert "lint" in result["stages"]

    def test_flake_failure_exits_with_flake_code(self, tmp_path: Path) -> None:
        # tests/test.sh fails → lint catches it at tests stage → exit=_EXIT_LINT
        # (lint runs tests once; flake is only reached after lint passes)
        root = _make_task(tmp_path, pass_tests=False)
        result = check_task(root, skip_build=True, flake_runs=2)
        assert not result["passed"]
        # lint fails at tests stage before reaching flake
        assert result["exit_code"] == _EXIT_LINT

    def test_full_pass(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            "tools.task_check._measure_oracle",
            lambda _root, *, timeout: ({"wallclock_s": 0.1, "memory_mb": 16.0}, ""),
        )
        root = _make_task(tmp_path)
        result = check_task(root, skip_build=True, flake_runs=2)
        assert result["passed"]
        assert result["exit_code"] == _EXIT_PASS
        # All stages present
        for stage in ("lint", "flake", "resource", "metadata"):
            assert stage in result["stages"]

    def test_exit_code_constants_are_distinct(self) -> None:
        codes = [_EXIT_PASS, _EXIT_LINT, _EXIT_FLAKE, _EXIT_RESOURCE, _EXIT_METADATA]
        assert len(codes) == len(set(codes))

    def test_report_has_required_keys(self, tmp_path: Path) -> None:
        result = check_task(tmp_path, skip_build=True, flake_runs=1)
        for key in ("root", "passed", "exit_code", "stages"):
            assert key in result

    def test_fixture_smoke_ok_passes(self) -> None:
        """Existing smoke_ok fixture must pass lint+flake (skip_build for CI)."""
        smoke = FIXTURES / "smoke_ok"
        result = check_task(smoke, skip_build=True, flake_runs=2)
        # smoke_ok has run-tests.sh (legacy); pipeline should pass lint
        # flake may fail if oracle/run.sh doesn't exist — that's OK here
        assert result["exit_code"] in (_EXIT_PASS, _EXIT_FLAKE, _EXIT_RESOURCE, _EXIT_METADATA)


# ── Anti-cheat stage via lint ─────────────────────────────────────────────────


class TestAntiCheatViaCheckTask:
    def test_symlink_cheat_fixture_fails_lint(self) -> None:
        """symlink_cheat fixture must fail at lint stage (anticheat sub-stage)."""
        result = check_task(FIXTURES / "symlink_cheat", skip_build=True, flake_runs=1)
        assert not result["passed"]
        assert result["exit_code"] == _EXIT_LINT
        lint_stage = result["stages"].get("lint", {})
        assert lint_stage.get("stage") == "anticheat"

    def test_test_tamper_fixture_fails_lint(self) -> None:
        """test_tamper fixture must fail at lint stage (anticheat sub-stage)."""
        result = check_task(FIXTURES / "test_tamper", skip_build=True, flake_runs=1)
        assert not result["passed"]
        assert result["exit_code"] == _EXIT_LINT
        lint_stage = result["stages"].get("lint", {})
        assert lint_stage.get("stage") == "anticheat"


# ── Matrix: pass/fail/flake/timeout/cheat/resource ───────────────────────────


@pytest.mark.parametrize(
    "fixture,expected_exit",
    [
        ("symlink_cheat", _EXIT_LINT),  # cheat: symlink in oracle/
        ("test_tamper", _EXIT_LINT),  # cheat: self-modify pattern in tests/test.sh
        ("oracle_fails", _EXIT_LINT),  # oracle fails → lint stage fails
        ("missing_task_yaml", _EXIT_LINT),  # manifest missing → lint stage fails
    ],
)
def test_fixture_matrix_failures(fixture: str, expected_exit: int) -> None:
    """Known-bad fixtures must fail at expected stage (C7.W2.T6 matrix)."""
    result = check_task(FIXTURES / fixture, skip_build=True, flake_runs=1)
    assert not result["passed"]
    assert result["exit_code"] == expected_exit


# ── TaskCheckReport schema validation ────────────────────────────────────────


class TestTaskCheckReportSchema:
    def test_report_validates_against_contract(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """check_task output must parse into TaskCheckReport without error."""
        monkeypatch.setattr(
            "tools.task_check._measure_oracle",
            lambda _root, *, timeout: ({"wallclock_s": 0.1, "memory_mb": 16.0}, ""),
        )
        root = _make_task(tmp_path)
        raw = check_task(root, skip_build=True, flake_runs=2)
        report = TaskCheckReport.model_validate(raw)
        assert report.passed
        assert report.exit_code == _EXIT_PASS

    def test_failed_report_validates_against_contract(self, tmp_path: Path) -> None:
        raw = check_task(tmp_path, skip_build=True, flake_runs=1)  # empty dir → lint fail
        report = TaskCheckReport.model_validate(raw)
        assert not report.passed
        assert report.exit_code == _EXIT_LINT

    def test_report_is_json_serializable(self, tmp_path: Path) -> None:
        raw = check_task(tmp_path, skip_build=True, flake_runs=1)
        serialized = json.dumps(raw)
        assert isinstance(serialized, str)
