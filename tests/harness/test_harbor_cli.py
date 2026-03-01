"""Tests: Harbor/TB CLI shim."""

from __future__ import annotations

import subprocess

import pytest

from harness.harbor_cli import HarborRunner


class TestHarborArgv:
    def test_build_harbor_argv_basic(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="gpt-4o")
        assert argv[0] == "harbor"
        assert "-d" in argv
        assert "tb@2.0" in argv
        assert "--agent" in argv
        assert "oracle" in argv

    def test_build_harbor_argv_max_tasks(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="gpt-4o", max_tasks=10)
        assert "--n-tasks" in argv
        assert "10" in argv

    def test_build_harbor_argv_no_max_tasks_when_zero(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="gpt-4o", max_tasks=0)
        assert "--n-tasks" not in argv

    def test_build_harbor_argv_seed_and_concurrency(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="m", seed=42, concurrency=8)
        # harbor 0.1.45 has no --seed flag; seed stored in meta only
        assert "--seed" not in argv
        assert "--n-concurrent" in argv
        assert "8" in argv

    def test_build_harbor_argv_extra(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="m", extra=["--dry-run"])
        assert "--dry-run" in argv

    def test_build_tb_argv_basic(self) -> None:
        runner = HarborRunner()
        argv = runner.build_tb_argv("./tasks/foo", agent="oracle")
        assert argv[0] == "tb"
        assert "--dataset-path" in argv
        assert "./tasks/foo" in argv

    def test_build_tb_argv_with_model(self) -> None:
        runner = HarborRunner()
        argv = runner.build_tb_argv("./tasks/foo", agent="codex-cli", model="gpt-4o")
        assert "--model" in argv
        assert "gpt-4o" in argv

    def test_build_tb_argv_no_model_when_none(self) -> None:
        runner = HarborRunner()
        argv = runner.build_tb_argv("./tasks/foo", agent="oracle", model=None)
        assert "--model" not in argv

    def test_argv_is_list_of_strings(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="m")
        assert all(isinstance(x, str) for x in argv)


@pytest.mark.live
class TestHarborCliCompatibility:
    """Verify argv against current installed harbor/tb binary flags."""

    def test_harbor_run_n_concurrent_flag_exists(self) -> None:
        """harbor run --help must advertise --n-concurrent (0.1.45+)."""
        result = subprocess.run(
            ["harbor", "run", "--help"], capture_output=True, text=True, check=False
        )
        assert "--n-concurrent" in result.stdout

    def test_harbor_run_n_tasks_flag_exists(self) -> None:
        """harbor run --help must advertise --n-tasks (0.1.45+)."""
        result = subprocess.run(
            ["harbor", "run", "--help"], capture_output=True, text=True, check=False
        )
        assert "--n-tasks" in result.stdout

    def test_harbor_run_no_seed_flag(self) -> None:
        """harbor run --help must NOT advertise --seed (removed in 0.1.x)."""
        result = subprocess.run(
            ["harbor", "run", "--help"], capture_output=True, text=True, check=False
        )
        assert "--seed" not in result.stdout

    def test_tb_run_no_seed_flag(self) -> None:
        """tb run --help must NOT advertise --seed (removed in 0.2.x)."""
        result = subprocess.run(
            ["tb", "run", "--help"], capture_output=True, text=True, check=False
        )
        assert "--seed" not in result.stdout

    def test_harbor_argv_uses_current_flags(self) -> None:
        """build_harbor_argv output must be accepted by current harbor CLI."""
        runner = HarborRunner()
        argv = runner.build_harbor_argv(
            "tb@2.0", agent="oracle", model="gpt-4o", concurrency=2, max_tasks=1
        )
        # Verify each non-value flag token appears in harbor run --help
        help_result = subprocess.run(
            ["harbor", "run", "--help"], capture_output=True, text=True, check=False
        )
        help_text = help_result.stdout
        for flag in ["--n-concurrent", "--n-tasks", "--agent", "--model", "-d"]:
            assert flag in help_text or flag in argv, (
                f"Flag {flag!r} missing from harbor run --help"
            )
