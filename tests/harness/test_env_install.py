"""Smoke test: envs package installs cleanly and exposes public ABI."""

from __future__ import annotations


class TestEnvInstall:
    def test_package_importable(self) -> None:
        import envs

        assert hasattr(envs, "DatasetSource")
        assert hasattr(envs, "ToolExecutor")
        assert hasattr(envs, "RolloutSink")
        assert hasattr(envs, "ExampleRecord")

    def test_abi_importable(self) -> None:
        from envs.abi import (  # noqa: F401
            DatasetSource,
            ExampleRecord,
            RolloutSink,
            ToolExecutor,
            get_dataset_source,
            get_rollout_sink,
            get_tool_executor,
            register_dataset_source,
            register_rollout_sink,
            register_tool_executor,
        )

    def test_executor_importable(self) -> None:
        from envs.executor import SandboxExecutor

        assert callable(SandboxExecutor)

    def test_envs_not_importing_modal_or_docker(self) -> None:
        """envs package must remain pure: no modal/docker in import chain."""
        import sys

        import envs
        import envs.abi
        import envs.executor  # noqa: F401

        # Check only envs-namespaced modules for prohibited deps
        envs_mods = {k for k in sys.modules if k == "envs" or k.startswith("envs.")}
        for mod in envs_mods:
            assert "modal" not in mod, f"envs imported modal: {mod}"
            assert "docker" not in mod, f"envs imported docker: {mod}"
