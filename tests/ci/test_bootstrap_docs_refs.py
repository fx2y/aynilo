"""Tests: bootstrap_c5.sh and SETUP.md reference correctness (C5.W1.T4)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO = Path(__file__).parent.parent.parent
BOOTSTRAP = REPO / "jobs" / "bootstrap_c5.sh"
SETUP = REPO / "SETUP.md"


class TestBootstrapScript:
    def test_script_exists(self) -> None:
        assert BOOTSTRAP.exists()

    def test_script_is_executable(self) -> None:
        assert os.access(BOOTSTRAP, os.X_OK)

    def test_dry_run_exits_zero(self) -> None:
        r = subprocess.run(
            ["bash", str(BOOTSTRAP), "--dry-run"],
            capture_output=True,
            text=True,
            cwd=str(REPO),
        )
        assert r.returncode == 0, f"stderr: {r.stderr}"

    def test_dry_run_mentions_sync(self) -> None:
        r = subprocess.run(
            ["bash", str(BOOTSTRAP), "--dry-run"],
            capture_output=True,
            text=True,
            cwd=str(REPO),
        )
        assert "uv sync" in r.stdout or "uv sync" in r.stderr

    def test_dry_run_mentions_rl_toml(self) -> None:
        r = subprocess.run(
            ["bash", str(BOOTSTRAP), "--dry-run"],
            capture_output=True,
            text=True,
            cwd=str(REPO),
        )
        combined = r.stdout + r.stderr
        assert "rl.toml" in combined

    def test_dry_run_no_wandb_without_key(self) -> None:
        """With no WANDB_API_KEY, script must skip wandb (not fail)."""
        env = {k: v for k, v in os.environ.items() if k != "WANDB_API_KEY"}
        env.pop("HF_TOKEN", None)
        r = subprocess.run(
            ["bash", str(BOOTSTRAP), "--dry-run"],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(REPO),
        )
        assert r.returncode == 0


class TestSetupMdRefs:
    def test_setup_exists(self) -> None:
        assert SETUP.exists()

    def test_setup_references_make_ci(self) -> None:
        content = SETUP.read_text()
        assert "make ci" in content

    def test_setup_references_uv_sync(self) -> None:
        content = SETUP.read_text()
        assert "uv sync" in content

    def test_setup_references_bootstrap(self) -> None:
        content = SETUP.read_text()
        assert "bootstrap" in content.lower()

    def test_setup_references_rl_toml(self) -> None:
        content = SETUP.read_text()
        assert "rl.toml" in content or "experiments/c5" in content
