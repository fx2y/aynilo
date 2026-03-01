"""Tests: report + diff path conventions for metric gate (C5.W4.T2)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.metric_gate import run_gate


class TestReportPaths:
    """Verify eval_reports/<run_id>/<step>.json convention via metric_gate API."""

    def test_run_gate_pure_function_no_io(self) -> None:
        """run_gate has no side effects; can be called without file I/O."""
        passed, failures, diffs = run_gate({"score": 0.9}, {"score": 0.8})
        assert passed
        assert isinstance(diffs, dict)
        assert isinstance(failures, list)

    def test_diff_structure_has_required_keys(self) -> None:
        _, _, diffs = run_gate(
            {"score": 0.7, "cost_usd": 0.10, "latency_s": 8.0},
            {"score": 0.8, "cost_usd": 0.05, "latency_s": 5.0},
        )
        # score diff always present
        assert "score" in diffs
        assert {"new", "base", "delta"} == set(diffs["score"].keys())

    def test_diff_cost_structure(self) -> None:
        _, _, diffs = run_gate(
            {"score": 0.8, "cost_usd": 0.06},
            {"score": 0.8, "cost_usd": 0.05},
        )
        assert "cost_usd" in diffs
        assert {"new", "base", "ratio"} == set(diffs["cost_usd"].keys())

    def test_diff_latency_structure(self) -> None:
        _, _, diffs = run_gate(
            {"score": 0.8, "latency_s": 6.0},
            {"score": 0.8, "latency_s": 5.0},
        )
        assert "latency_s" in diffs
        assert {"new", "base", "ratio"} == set(diffs["latency_s"].keys())


class TestReportFileNaming:
    """Verify the report file naming convention eval_reports/<run>/<step>.json."""

    def test_gate_writes_to_specified_path(self, tmp_path: Path) -> None:
        import subprocess

        GATE = Path(__file__).parent.parent.parent / "tools" / "metric_gate.py"
        baseline = tmp_path / "eval_reports" / "baseline.json"
        baseline.parent.mkdir(parents=True)
        baseline.write_text(json.dumps({"score": 0.80}))

        new_report = tmp_path / "eval_reports" / "run42" / "step100.json"
        new_report.parent.mkdir(parents=True)
        new_report.write_text(json.dumps({"score": 0.82}))

        diff_path = tmp_path / "eval_reports" / "run42" / "step100_diff.json"
        subprocess.run(
            [sys.executable, str(GATE), str(new_report), str(baseline), "--out", str(diff_path)],
            check=True,
        )
        assert diff_path.exists()
        diff = json.loads(diff_path.read_text())
        assert diff["passed"] is True
