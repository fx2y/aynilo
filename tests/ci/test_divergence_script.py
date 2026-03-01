"""Tests: jobs/divergence_triage.sh emergency knobs (C5.W5.T5)."""

from __future__ import annotations

import os
import subprocess
import tomllib
from pathlib import Path

SCRIPT = Path(__file__).parent.parent.parent / "jobs" / "divergence_triage.sh"


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


class TestDivergenceTriageScript:
    def test_script_exists_and_executable(self) -> None:
        assert SCRIPT.exists()
        assert os.access(SCRIPT, os.X_OK)

    def test_dry_run_does_not_write_file(self, tmp_path: Path) -> None:
        exp_dir = tmp_path / "experiments" / "c5"
        r = _run([str(exp_dir), "--dry-run"], cwd=tmp_path)
        assert r.returncode == 0
        assert "DRY RUN" in r.stdout
        # File must NOT be written in dry-run mode
        assert not (exp_dir / "overrides" / "divergence.toml").exists()

    def test_creates_overrides_dir_and_file(self, tmp_path: Path) -> None:
        exp_dir = tmp_path / "experiments" / "c5"
        r = _run([str(exp_dir)], cwd=tmp_path)
        assert r.returncode == 0
        out_file = exp_dir / "overrides" / "divergence.toml"
        assert out_file.exists(), f"Expected {out_file}"

    def test_output_is_valid_toml(self, tmp_path: Path) -> None:
        exp_dir = tmp_path / "experiments" / "c5"
        _run([str(exp_dir)], cwd=tmp_path)
        out_file = exp_dir / "overrides" / "divergence.toml"
        with out_file.open("rb") as f:
            cfg = tomllib.load(f)
        # Required sections
        assert "orchestrator" in cfg
        assert "training" in cfg

    def test_overrides_contain_emergency_knobs(self, tmp_path: Path) -> None:
        exp_dir = tmp_path / "experiments" / "c5"
        _run([str(exp_dir)], cwd=tmp_path)
        out_file = exp_dir / "overrides" / "divergence.toml"
        with out_file.open("rb") as f:
            cfg = tomllib.load(f)
        tr = cfg["training"]
        orch = cfg["orchestrator"]
        # Knobs must be present and within emergency ranges
        assert orch["max_tokens"] < 256, "max_tokens should be reduced"
        assert tr["lr"] < 1e-6, "lr should be very low"
        assert tr["clip_ratio"] > 0.2, "clip_ratio should be raised"

    def test_idempotent_overwrite(self, tmp_path: Path) -> None:
        """Running twice must not error; second write overwrites first."""
        exp_dir = tmp_path / "experiments" / "c5"
        _run([str(exp_dir)], cwd=tmp_path)
        r2 = _run([str(exp_dir)], cwd=tmp_path)
        assert r2.returncode == 0

    def test_default_exp_dir(self, tmp_path: Path) -> None:
        """Without arg, defaults to experiments/c5 relative to cwd."""
        r = _run(["--dry-run"], cwd=tmp_path)
        assert r.returncode == 0
        assert "experiments/c5" in r.stdout
