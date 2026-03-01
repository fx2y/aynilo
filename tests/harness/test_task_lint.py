"""Tests: task_lint (Docker-free; uses skip_build=True)."""

from __future__ import annotations

from pathlib import Path

from harness.task_lint import lint_task, run_oracle, run_task_tests

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tasks"


class TestLintTaskManifest:
    def test_missing_task_yaml_fails_manifest(self) -> None:
        res = lint_task(FIXTURES / "missing_task_yaml", skip_build=True)
        assert not res["passed"]
        assert res["stage"] == "manifest"
        assert "task.yaml" in res["logs"]

    def test_empty_dir_fails_manifest(self, tmp_path: Path) -> None:
        res = lint_task(tmp_path, skip_build=True)
        assert not res["passed"]
        assert res["stage"] == "manifest"

    def test_oracle_fails_stage(self) -> None:
        res = lint_task(FIXTURES / "oracle_fails", skip_build=True)
        assert not res["passed"]
        assert res["stage"] == "oracle"

    def test_smoke_ok_passes(self) -> None:
        res = lint_task(FIXTURES / "smoke_ok", skip_build=True)
        assert res["passed"]
        assert res["stage"] == "pass"

    def test_result_has_required_keys(self) -> None:
        res = lint_task(FIXTURES / "smoke_ok", skip_build=True)
        for key in ("root", "passed", "stage", "logs", "stdout_tail", "stderr_tail"):
            assert key in res


class TestRunOracle:
    def test_no_solution_sh_passes(self, tmp_path: Path) -> None:
        ok, _, _ = run_oracle(tmp_path)
        assert ok

    def test_solution_passes(self) -> None:
        ok, _, _ = run_oracle(FIXTURES / "smoke_ok")
        assert ok

    def test_solution_fails(self) -> None:
        ok, _, _ = run_oracle(FIXTURES / "oracle_fails")
        assert not ok


class TestRunTaskTests:
    def test_run_tests_sh_passes(self) -> None:
        ok, _, _ = run_task_tests(FIXTURES / "smoke_ok")
        assert ok

    def test_no_run_tests_fallback_pytest(self, tmp_path: Path) -> None:
        # tmp_path has no run-tests.sh and no tests; pytest finds nothing and exits 0 or 5
        # We only check it doesn't raise
        run_task_tests(tmp_path)
