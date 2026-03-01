"""Tests: metric_gate threshold logic + machine-readable diff (C5.W3.T3, C5.K3)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.metric_gate import run_gate

_BASE = {"score": 0.8, "cost_usd": 0.10, "latency_s": 5.0}


class TestRunGateScore:
    def test_pass_when_score_within_epsilon(self) -> None:
        passed, failures, _ = run_gate({"score": 0.79}, {"score": 0.8}, epsilon=0.02)
        assert passed
        assert not failures

    def test_fail_when_score_regresses_beyond_epsilon(self) -> None:
        passed, failures, _ = run_gate({"score": 0.77}, {"score": 0.8}, epsilon=0.02)
        assert not passed
        assert any("score" in f for f in failures)

    def test_score_delta_in_diffs(self) -> None:
        _, _, diffs = run_gate({"score": 0.7}, {"score": 0.8})
        assert "delta" in diffs["score"]
        assert diffs["score"]["delta"] == pytest.approx(-0.1, abs=1e-6)

    def test_score_improvement_passes(self) -> None:
        passed, _, _ = run_gate({"score": 0.95}, {"score": 0.8})
        assert passed


class TestRunGateCost:
    def test_pass_when_cost_within_multiplier(self) -> None:
        passed, _failures, _ = run_gate(
            {"score": 0.8, "cost_usd": 0.10},
            {"score": 0.8, "cost_usd": 0.10},
            cost_multiplier=1.1,
        )
        assert passed

    def test_fail_when_cost_exceeds_multiplier(self) -> None:
        passed, failures, _ = run_gate(
            {"score": 0.8, "cost_usd": 0.15},
            {"score": 0.8, "cost_usd": 0.10},
            cost_multiplier=1.1,
        )
        assert not passed
        assert any("cost" in f for f in failures)

    def test_cost_skipped_when_missing_from_new(self) -> None:
        passed, _failures, diffs = run_gate(
            {"score": 0.8},
            {"score": 0.8, "cost_usd": 0.10},
        )
        assert passed
        assert "cost_usd" not in diffs

    def test_cost_skipped_when_missing_from_baseline(self) -> None:
        passed, _failures, diffs = run_gate(
            {"score": 0.8, "cost_usd": 0.10},
            {"score": 0.8},
        )
        assert passed
        assert "cost_usd" not in diffs

    def test_cost_ratio_in_diffs(self) -> None:
        _, _, diffs = run_gate(
            {"score": 0.8, "cost_usd": 0.12},
            {"score": 0.8, "cost_usd": 0.10},
        )
        assert "ratio" in diffs["cost_usd"]
        assert diffs["cost_usd"]["ratio"] == pytest.approx(1.2, abs=0.001)


class TestRunGateLatency:
    def test_pass_when_latency_within_multiplier(self) -> None:
        passed, _, _ = run_gate(
            {"score": 0.8, "latency_s": 5.0},
            {"score": 0.8, "latency_s": 5.0},
            latency_multiplier=1.1,
        )
        assert passed

    def test_fail_when_latency_exceeds_multiplier(self) -> None:
        passed, failures, _ = run_gate(
            {"score": 0.8, "latency_s": 7.0},
            {"score": 0.8, "latency_s": 5.0},
            latency_multiplier=1.1,
        )
        assert not passed
        assert any("latency" in f for f in failures)

    def test_latency_skipped_when_missing(self) -> None:
        _passed, _, diffs = run_gate({"score": 0.8}, {"score": 0.8})
        assert "latency_s" not in diffs


class TestRunGateMultipleBreaches:
    def test_all_breached_listed(self) -> None:
        passed, failures, _ = run_gate(
            {"score": 0.5, "cost_usd": 0.20, "latency_s": 10.0},
            {"score": 0.8, "cost_usd": 0.10, "latency_s": 5.0},
            epsilon=0.02,
            cost_multiplier=1.1,
            latency_multiplier=1.1,
        )
        assert not passed
        assert len(failures) == 3

    def test_pass_requires_all_gates_clear(self) -> None:
        passed, _, _ = run_gate(
            {"score": 0.79, "cost_usd": 0.10, "latency_s": 5.0},
            {"score": 0.8, "cost_usd": 0.10, "latency_s": 5.0},
            epsilon=0.02,
        )
        assert passed


class TestRunGateDiffStructure:
    def test_diff_has_score_cost_latency(self) -> None:
        _, _, diffs = run_gate(_BASE, _BASE)
        assert "score" in diffs
        assert "cost_usd" in diffs
        assert "latency_s" in diffs

    def test_diff_is_machine_readable(self) -> None:
        _, _, diffs = run_gate(_BASE, _BASE)
        # Must serialize cleanly to JSON
        json.dumps(diffs)


class TestMetricGateCLI:
    def _run_cli(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "tools.metric_gate", *args],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent.parent.parent),
        )

    def test_help_exits_zero(self) -> None:
        r = self._run_cli(["--help"])
        assert r.returncode == 0

    def test_pass_outputs_gate_pass(self, tmp_path: Path) -> None:
        new_f = tmp_path / "new.json"
        base_f = tmp_path / "base.json"
        new_f.write_text(json.dumps({"score": 0.8}))
        base_f.write_text(json.dumps({"score": 0.8}))
        r = self._run_cli([str(new_f), str(base_f)])
        assert r.returncode == 0
        assert "GATE PASS" in r.stdout

    def test_fail_exits_one(self, tmp_path: Path) -> None:
        new_f = tmp_path / "new.json"
        base_f = tmp_path / "base.json"
        new_f.write_text(json.dumps({"score": 0.5}))
        base_f.write_text(json.dumps({"score": 0.8}))
        r = self._run_cli([str(new_f), str(base_f)])
        assert r.returncode == 1
        assert "GATE FAIL" in r.stderr

    def test_diff_written_on_request(self, tmp_path: Path) -> None:
        new_f = tmp_path / "new.json"
        base_f = tmp_path / "base.json"
        out_f = tmp_path / "diff.json"
        new_f.write_text(json.dumps({"score": 0.5}))
        base_f.write_text(json.dumps({"score": 0.8}))
        self._run_cli([str(new_f), str(base_f), "--out", str(out_f)])
        data = json.loads(out_f.read_text())
        assert "passed" in data
        assert "failures" in data
        assert "diffs" in data

    def test_custom_epsilon(self, tmp_path: Path) -> None:
        new_f = tmp_path / "new.json"
        base_f = tmp_path / "base.json"
        new_f.write_text(json.dumps({"score": 0.75}))
        base_f.write_text(json.dumps({"score": 0.8}))
        r = self._run_cli([str(new_f), str(base_f), "--epsilon", "0.10"])
        assert r.returncode == 0
