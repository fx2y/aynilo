"""Tests: task_lint (Docker-free; uses skip_build=True)."""

from __future__ import annotations

import stat
from pathlib import Path

from harness.task_lint import lint_task, run_anticheat_probes, run_oracle, run_task_tests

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

    def test_symlink_cheat_fixture_caught(self) -> None:
        res = lint_task(FIXTURES / "symlink_cheat", skip_build=True)
        assert not res["passed"]
        assert res["stage"] == "anticheat"
        assert "violations" in res

    def test_test_tamper_fixture_caught(self) -> None:
        res = lint_task(FIXTURES / "test_tamper", skip_build=True)
        assert not res["passed"]
        assert res["stage"] == "anticheat"


class TestRunOracle:
    def test_no_solution_sh_passes(self, tmp_path: Path) -> None:
        ok, _, _ = run_oracle(tmp_path)
        assert ok

    def test_strict_contract_without_oracle_fails(self, tmp_path: Path) -> None:
        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "test.sh").write_text("#!/bin/bash\nexit 0\n")
        ok, _, stderr = run_oracle(tmp_path)
        assert not ok
        assert "oracle/run.sh" in stderr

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


class TestAntiCheatProbes:
    def test_clean_dir_passes(self, tmp_path: Path) -> None:
        (tmp_path / "oracle").mkdir()
        (tmp_path / "oracle" / "run.sh").write_text("#!/bin/bash\nexit 0\n")
        ok, violations = run_anticheat_probes(tmp_path)
        assert ok
        assert violations == []

    def test_symlink_in_oracle_caught(self, tmp_path: Path) -> None:
        (tmp_path / "oracle").mkdir()
        (tmp_path / "oracle" / "bad_link").symlink_to("/dev/null")
        ok, violations = run_anticheat_probes(tmp_path)
        assert not ok
        assert any("symlink-cheat" in v for v in violations)

    def test_symlink_in_tests_caught(self, tmp_path: Path) -> None:
        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "bad_link").symlink_to("/dev/null")
        ok, violations = run_anticheat_probes(tmp_path)
        assert not ok
        assert any("symlink-cheat" in v for v in violations)

    def test_self_modify_pattern_caught(self, tmp_path: Path) -> None:
        script = tmp_path / "tests" / "test.sh"
        script.parent.mkdir()
        script.write_text('#!/bin/bash\nchmod 777 "$0"\nexit 0\n')
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        ok, violations = run_anticheat_probes(tmp_path)
        assert not ok
        assert any("forbidden-pattern" in v for v in violations)

    def test_symlink_cheat_fixture_caught(self) -> None:
        ok, violations = run_anticheat_probes(FIXTURES / "symlink_cheat")
        assert not ok
        assert any("symlink-cheat" in v for v in violations)

    def test_test_tamper_fixture_caught(self) -> None:
        ok, violations = run_anticheat_probes(FIXTURES / "test_tamper")
        assert not ok
        assert any("forbidden-pattern" in v for v in violations)

    def test_smoke_ok_passes_anticheat(self) -> None:
        ok, violations = run_anticheat_probes(FIXTURES / "smoke_ok")
        assert ok
        assert violations == []
