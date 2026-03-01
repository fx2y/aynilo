"""Tests: jobs/checkpoint_publish.sh discovery + validation (C5.W4.T4)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent.parent / "jobs" / "checkpoint_publish.sh"


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


class TestCheckpointPublishScript:
    def test_script_exists_and_executable(self) -> None:
        assert SCRIPT.exists()
        assert os.access(SCRIPT, os.X_OK)

    def test_fails_without_args(self) -> None:
        r = _run([])
        assert r.returncode == 2
        assert "usage" in r.stderr.lower()

    def test_fails_on_missing_dir(self, tmp_path: Path) -> None:
        r = _run([str(tmp_path / "nonexistent")])
        assert r.returncode == 1
        assert "not found" in r.stderr

    def test_fails_on_empty_checkpoint_dir(self, tmp_path: Path) -> None:
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        r = _run([str(ckpt_dir)])
        assert r.returncode == 1
        assert "no checkpoint files" in r.stderr

    def test_discovers_pt_files(self, tmp_path: Path) -> None:
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        (ckpt_dir / "model.pt").touch()
        r = _run([str(ckpt_dir)])
        assert r.returncode == 0
        assert "model.pt" in r.stdout

    def test_discovers_safetensors(self, tmp_path: Path) -> None:
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        (ckpt_dir / "model.safetensors").touch()
        r = _run([str(ckpt_dir)])
        assert r.returncode == 0
        assert "model.safetensors" in r.stdout

    def test_discovers_config_json(self, tmp_path: Path) -> None:
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        (ckpt_dir / "config.json").write_text("{}")
        r = _run([str(ckpt_dir)])
        assert r.returncode == 0
        assert "config.json" in r.stdout

    def test_dry_run_without_repo_exits_0(self, tmp_path: Path) -> None:
        """No hf_repo arg = dry run; must exit 0."""
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        (ckpt_dir / "model.pt").touch()
        r = _run([str(ckpt_dir)])
        assert r.returncode == 0
        assert "DRY RUN" in r.stdout

    def test_reports_file_count(self, tmp_path: Path) -> None:
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        (ckpt_dir / "model.pt").touch()
        (ckpt_dir / "config.json").write_text("{}")
        r = _run([str(ckpt_dir)])
        assert "2 checkpoint file(s)" in r.stdout

    def test_non_recursive_discovery(self, tmp_path: Path) -> None:
        """Only top-level files discovered; nested pt files ignored."""
        ckpt_dir = tmp_path / "ckpt"
        ckpt_dir.mkdir()
        nested = ckpt_dir / "sub"
        nested.mkdir()
        (nested / "deep.pt").touch()
        r = _run([str(ckpt_dir)])
        assert r.returncode == 1  # no top-level checkpoint files
