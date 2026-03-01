"""Tests: ci/run_eval.sh path conventions + argument handling (C5.W4.T2)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent.parent / "ci" / "run_eval.sh"


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
    )


class TestRunEvalScript:
    def test_script_exists_and_executable(self) -> None:
        assert SCRIPT.exists()
        assert os.access(SCRIPT, os.X_OK)

    def test_fails_without_model(self, tmp_path: Path) -> None:
        r = _run([], cwd=tmp_path)
        assert r.returncode == 2
        assert "--model is required" in r.stderr

    def test_unknown_arg_exits_2(self, tmp_path: Path) -> None:
        r = _run(["--bogus-flag", "x"], cwd=tmp_path)
        assert r.returncode == 2

    def test_help_exits_0(self, tmp_path: Path) -> None:
        r = _run(["--help"], cwd=tmp_path)
        assert r.returncode == 0

    def test_dry_run_creates_report_dir(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--model",
                "primeintellect/aynilo-base",
                "--run-id",
                "testrun001",
                "--step",
                "ckpt100",
                "--reports-dir",
                "eval_reports",
                "--dry-run",
            ],
            cwd=tmp_path,
        )
        assert r.returncode == 0
        report_dir = tmp_path / "eval_reports" / "testrun001"
        assert report_dir.is_dir()

    def test_dry_run_emits_report_path(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--model",
                "org/model",
                "--run-id",
                "run42",
                "--step",
                "step200",
                "--reports-dir",
                "eval_reports",
                "--dry-run",
            ],
            cwd=tmp_path,
        )
        assert r.returncode == 0
        # Path convention: eval_reports/<run_id>/<step>.json
        assert "REPORT_PATH=eval_reports/run42/step200.json" in r.stdout

    def test_dry_run_emits_diff_path(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--model",
                "org/model",
                "--run-id",
                "run42",
                "--step",
                "step200",
                "--reports-dir",
                "eval_reports",
                "--dry-run",
            ],
            cwd=tmp_path,
        )
        assert "DIFF_PATH=eval_reports/run42/step200_diff.json" in r.stdout

    def test_dry_run_writes_stub_report(self, tmp_path: Path) -> None:
        r = _run(
            [
                "--model",
                "org/model",
                "--run-id",
                "run42",
                "--step",
                "step200",
                "--reports-dir",
                "eval_reports",
                "--dry-run",
            ],
            cwd=tmp_path,
        )
        assert r.returncode == 0
        report = tmp_path / "eval_reports" / "run42" / "step200.json"
        assert report.exists()
        payload = json.loads(report.read_text())
        assert payload["model"] == "org/model"
        assert payload["score"] == 0.0


class TestReportPathConvention:
    """Verify eval_reports/<run_id>/<step>.json naming convention."""

    def test_path_contains_run_id_and_step(self, tmp_path: Path) -> None:
        run_id = "myrun-abc"
        step = "step500"
        r = _run(
            [
                "--model",
                "org/model",
                "--run-id",
                run_id,
                "--step",
                step,
                "--dry-run",
            ],
            cwd=tmp_path,
        )
        assert f"REPORT_PATH=eval_reports/{run_id}/{step}.json" in r.stdout

    def test_default_step_is_latest(self, tmp_path: Path) -> None:
        r = _run(
            ["--model", "org/model", "--run-id", "run1", "--dry-run"],
            cwd=tmp_path,
        )
        assert "REPORT_PATH=eval_reports/run1/latest.json" in r.stdout
