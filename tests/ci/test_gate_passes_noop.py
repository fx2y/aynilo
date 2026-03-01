"""No-op stability test: gate passes when report is within noise floor (C5.W3.T5).

Noise floor bounds (explicit, as required by done_criteria):
  score epsilon = 0.02   (default in metric_gate.py)
  cost ratio    = 1.10   (10% tolerance)
  latency ratio = 1.10   (10% tolerance)

These fixtures represent "no meaningful change" — gate must pass (CI green).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tools.metric_gate import run_gate

GATE = Path(__file__).parent.parent.parent / "tools" / "metric_gate.py"


def _cli(
    new: dict, baseline: dict, tmp_path: Path, extra: list[str] | None = None
) -> subprocess.CompletedProcess[str]:
    new_f = tmp_path / "new.json"
    base_f = tmp_path / "base.json"
    new_f.write_text(json.dumps(new))
    base_f.write_text(json.dumps(baseline))
    return subprocess.run(
        [sys.executable, str(GATE), str(new_f), str(base_f), *(extra or [])],
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# No-op fixtures: within noise floor on all dimensions
# ---------------------------------------------------------------------------

# Noise floor: score improves slightly (within epsilon)
_NOOP_SAME = {"score": 0.75, "cost_usd": 1.00, "latency_s": 5.00}
_NOOP_IMPROVED_SCORE = {"score": 0.76, "cost_usd": 1.00, "latency_s": 5.00}
_NOOP_WITHIN_EPSILON = {
    "score": 0.74,
    "cost_usd": 1.00,
    "latency_s": 5.00,
}  # delta=-0.01 < epsilon=0.02
_NOOP_WITHIN_COST = {"score": 0.75, "cost_usd": 1.05, "latency_s": 5.00}  # ratio=1.05 < 1.10
_NOOP_WITHIN_LATENCY = {"score": 0.75, "cost_usd": 1.00, "latency_s": 5.40}  # ratio=1.08 < 1.10

BASELINE = {"score": 0.75, "cost_usd": 1.00, "latency_s": 5.00}


class TestGatePassesNoOpPureAPI:
    """Test run_gate() pure API — no subprocess overhead (noise-floor bounds explicit)."""

    def test_identical_report_passes(self) -> None:
        passed, failures, _ = run_gate(_NOOP_SAME, BASELINE)
        assert passed, f"gate should pass on identical report: {failures}"

    def test_score_improvement_passes(self) -> None:
        passed, failures, _ = run_gate(_NOOP_IMPROVED_SCORE, BASELINE)
        assert passed, f"gate should pass on score improvement: {failures}"

    def test_score_within_epsilon_passes(self) -> None:
        # delta = -0.01, epsilon = 0.02 → should pass
        passed, failures, _ = run_gate(_NOOP_WITHIN_EPSILON, BASELINE)
        assert passed, f"gate should pass within epsilon=0.02: {failures}"

    def test_cost_within_multiplier_passes(self) -> None:
        # ratio = 1.05, limit = 1.10 → should pass
        passed, failures, _ = run_gate(_NOOP_WITHIN_COST, BASELINE)
        assert passed, f"gate should pass within cost_multiplier=1.10: {failures}"

    def test_latency_within_multiplier_passes(self) -> None:
        # ratio = 1.08, limit = 1.10 → should pass
        passed, failures, _ = run_gate(_NOOP_WITHIN_LATENCY, BASELINE)
        assert passed, f"gate should pass within latency_multiplier=1.10: {failures}"

    def test_missing_cost_skips_cost_gate(self) -> None:
        new = {"score": 0.75}  # no cost_usd
        passed, _failures, diffs = run_gate(new, BASELINE)
        assert passed
        assert "cost_usd" not in diffs

    def test_missing_latency_skips_latency_gate(self) -> None:
        new = {"score": 0.75}  # no latency_s
        passed, _failures, diffs = run_gate(new, BASELINE)
        assert passed
        assert "latency_s" not in diffs

    def test_returns_zero_failures_on_noop(self) -> None:
        _, failures, _ = run_gate(_NOOP_SAME, BASELINE)
        assert failures == []


class TestGatePassesNoOpCLI:
    """CLI green on no-op fixture within thresholds (done_criteria)."""

    def test_cli_exits_zero_on_identical(self, tmp_path: Path) -> None:
        r = _cli(_NOOP_SAME, BASELINE, tmp_path)
        assert r.returncode == 0, r.stderr

    def test_cli_prints_gate_pass(self, tmp_path: Path) -> None:
        r = _cli(_NOOP_SAME, BASELINE, tmp_path)
        assert "GATE PASS" in r.stdout

    def test_cli_exits_zero_within_epsilon(self, tmp_path: Path) -> None:
        # score delta = -0.01, epsilon default 0.02
        r = _cli(_NOOP_WITHIN_EPSILON, BASELINE, tmp_path)
        assert r.returncode == 0, r.stderr

    def test_cli_custom_epsilon_strict_pass(self, tmp_path: Path) -> None:
        # delta = -0.01, explicit epsilon = 0.05 → still passes
        r = _cli(_NOOP_WITHIN_EPSILON, BASELINE, tmp_path, ["--epsilon", "0.05"])
        assert r.returncode == 0, r.stderr
