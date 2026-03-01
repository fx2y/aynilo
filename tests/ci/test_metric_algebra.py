"""Tests: economics metric algebra — centralized formula lock (C5.W2.T3).

score_per_dollar = score / max(cost_usd, 1e-9)
score_per_sec    = score / max(latency_s, 1e-9)
Both formulas live in tools.metric_gate.compute_economics only; never duplicated.
"""

from __future__ import annotations

import pytest

from tools.metric_gate import compute_economics


class TestComputeEconomics:
    def test_normal_inputs(self) -> None:
        spd, sps = compute_economics(score=0.8, cost_usd=0.1, latency_s=5.0)
        assert spd == pytest.approx(8.0, rel=1e-5)
        assert sps == pytest.approx(0.16, rel=1e-5)

    def test_zero_cost_no_division_error(self) -> None:
        spd, sps = compute_economics(score=0.5, cost_usd=0.0, latency_s=2.0)
        # 0.0 cost = "not measured" sentinel; returns 0.0 to maintain backcompat.
        assert spd == pytest.approx(0.0)
        assert sps == pytest.approx(0.25)

    def test_zero_latency_no_division_error(self) -> None:
        spd, sps = compute_economics(score=0.5, cost_usd=1.0, latency_s=0.0)
        assert spd == pytest.approx(0.5)
        assert sps == pytest.approx(0.0)

    def test_both_zero_no_error(self) -> None:
        spd, sps = compute_economics(score=0.0, cost_usd=0.0, latency_s=0.0)
        assert spd == pytest.approx(0.0)
        assert sps == pytest.approx(0.0)

    def test_score_zero_gives_zero_economics(self) -> None:
        spd, sps = compute_economics(score=0.0, cost_usd=1.0, latency_s=1.0)
        assert spd == pytest.approx(0.0)
        assert sps == pytest.approx(0.0)

    def test_returns_rounded_to_6_decimals(self) -> None:
        spd, sps = compute_economics(score=1.0, cost_usd=3.0, latency_s=7.0)
        # round(1/3, 6) = 0.333333
        assert spd == pytest.approx(round(1 / 3.0, 6), rel=1e-6)
        assert sps == pytest.approx(round(1 / 7.0, 6), rel=1e-6)

    def test_high_score_high_spd(self) -> None:
        spd, _sps = compute_economics(score=1.0, cost_usd=0.01, latency_s=1.0)
        assert spd == pytest.approx(100.0, rel=1e-4)

    def test_eval_report_uses_same_formula(self) -> None:
        """EvalReport must use compute_economics; formulas must match."""
        from envs.reporting import EvalReport

        r = EvalReport(model="m", score=0.8, cost_usd=0.1, latency_s=5.0)
        spd, sps = compute_economics(0.8, 0.1, 5.0)
        assert r.score_per_dollar == pytest.approx(spd)
        assert r.score_per_sec == pytest.approx(sps)

    def test_negative_cost_treated_as_zero(self) -> None:
        """Negative cost: treated as <=0, returns 0.0 sentinel."""
        spd, _ = compute_economics(score=1.0, cost_usd=-1.0, latency_s=1.0)
        assert spd == pytest.approx(0.0)
