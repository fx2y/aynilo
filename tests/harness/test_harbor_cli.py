"""Tests: Harbor/TB CLI shim."""

from __future__ import annotations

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
        assert "--max-tasks" in argv
        assert "10" in argv

    def test_build_harbor_argv_no_max_tasks_when_zero(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="gpt-4o", max_tasks=0)
        assert "--max-tasks" not in argv

    def test_build_harbor_argv_seed_and_concurrency(self) -> None:
        runner = HarborRunner()
        argv = runner.build_harbor_argv("tb@2.0", agent="oracle", model="m", seed=42, concurrency=8)
        assert "--seed" in argv
        assert "42" in argv
        assert "--concurrency" in argv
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
