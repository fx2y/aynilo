"""Tests: metric_gate.py regression gate logic + CLI behavior."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).parent.parent.parent / "tools" / "metric_gate.py"


def _write(
    path: Path, score: float, cost_usd: float | None = None, latency_s: float | None = None
) -> None:
    data: dict = {"score": score}
    if cost_usd is not None:
        data["cost_usd"] = cost_usd
    if latency_s is not None:
        data["latency_s"] = latency_s
    path.write_text(json.dumps(data))


def _run(new: Path, base: Path, extra: list[str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(GATE), str(new), str(base), *(extra or [])],
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# Score gate
# ---------------------------------------------------------------------------


class TestScoreGate:
    def test_fails_on_score_regression(self, tmp_path: Path) -> None:
        baseline = tmp_path / "baseline.json"
        degraded = tmp_path / "degraded.json"
        _write(baseline, score=0.80)
        _write(degraded, score=0.50)  # delta = -0.30, well below epsilon=0.02
        r = _run(degraded, baseline)
        assert r.returncode == 1
        assert "score regression" in r.stderr

    def test_passes_within_epsilon(self, tmp_path: Path) -> None:
        baseline = tmp_path / "baseline.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80)
        _write(new, score=0.79)  # delta = -0.01, within default epsilon=0.02
        r = _run(new, baseline)
        assert r.returncode == 0
        assert "GATE PASS" in r.stdout

    def test_passes_on_improvement(self, tmp_path: Path) -> None:
        baseline = tmp_path / "baseline.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.70)
        _write(new, score=0.85)
        r = _run(new, baseline)
        assert r.returncode == 0

    def test_custom_epsilon(self, tmp_path: Path) -> None:
        baseline = tmp_path / "baseline.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80)
        _write(new, score=0.75)  # delta=-0.05; fails with epsilon=0.02, passes with 0.10
        r_strict = _run(new, baseline)
        assert r_strict.returncode == 1
        r_loose = _run(new, baseline, ["--epsilon", "0.10"])
        assert r_loose.returncode == 0


# ---------------------------------------------------------------------------
# Cost gate
# ---------------------------------------------------------------------------


class TestCostGate:
    def test_fails_on_cost_regression(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80, cost_usd=0.05)
        _write(new, score=0.80, cost_usd=0.20)  # 4x cost = regression
        r = _run(new, baseline)
        assert r.returncode == 1
        assert "cost regression" in r.stderr

    def test_passes_within_multiplier(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80, cost_usd=0.05)
        _write(new, score=0.80, cost_usd=0.055)  # 1.1x = exactly at limit
        r = _run(new, baseline)
        assert r.returncode == 0

    def test_skips_if_cost_missing_from_either(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80)  # no cost
        _write(new, score=0.80, cost_usd=100.0)  # new has cost, baseline doesn't
        r = _run(new, baseline)
        assert r.returncode == 0  # gate skipped; no cost_usd in baseline


# ---------------------------------------------------------------------------
# Latency gate
# ---------------------------------------------------------------------------


class TestLatencyGate:
    def test_fails_on_latency_regression(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        _write(baseline, score=0.80, latency_s=5.0)
        _write(new, score=0.80, latency_s=20.0)  # 4x latency
        r = _run(new, baseline)
        assert r.returncode == 1
        assert "latency regression" in r.stderr


# ---------------------------------------------------------------------------
# Diff output
# ---------------------------------------------------------------------------


class TestDiffOutput:
    def test_writes_diff_json_on_failure(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        diff_out = tmp_path / "diff.json"
        _write(baseline, score=0.80)
        _write(new, score=0.50)
        _run(new, baseline, ["--out", str(diff_out)])
        assert diff_out.exists()
        diff = json.loads(diff_out.read_text())
        assert diff["passed"] is False
        assert "score" in diff["diffs"]
        assert len(diff["failures"]) > 0

    def test_writes_diff_json_on_pass(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        diff_out = tmp_path / "diff.json"
        _write(baseline, score=0.80)
        _write(new, score=0.82)
        _run(new, baseline, ["--out", str(diff_out)])
        assert diff_out.exists()
        diff = json.loads(diff_out.read_text())
        assert diff["passed"] is True
        assert diff["failures"] == []

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        baseline = tmp_path / "base.json"
        new = tmp_path / "new.json"
        diff_out = tmp_path / "nested" / "deep" / "diff.json"
        _write(baseline, score=0.80)
        _write(new, score=0.80)
        _run(new, baseline, ["--out", str(diff_out)])
        assert diff_out.exists()


# ---------------------------------------------------------------------------
# CLI error handling
# ---------------------------------------------------------------------------


class TestCliErrors:
    def test_missing_file_exits_2(self, tmp_path: Path) -> None:
        r = _run(tmp_path / "missing.json", tmp_path / "also_missing.json")
        assert r.returncode == 2

    def test_gate_module_importable(self) -> None:
        """run_gate is a pure function importable for programmatic use."""
        from tools.metric_gate import run_gate

        passed, failures, diffs = run_gate({"score": 0.9}, {"score": 0.8})
        assert passed
        assert failures == []
        assert "score" in diffs
