"""Tests: metric_gate validation — fail closed on malformed/invalid reports (C5.W2.T4).

Gate refuses malformed reports; exact offending path in failure message.
No silent coercion: NaN/inf/missing/out-of-range all rejected.
"""

from __future__ import annotations

import math

from tools.metric_gate import run_gate, validate_report

_GOOD = {"score": 0.8, "cost_usd": 0.10, "latency_s": 5.0}


class TestValidateReport:
    def test_valid_minimal_passes(self) -> None:
        assert validate_report({"score": 0.5}) == []

    def test_valid_full_passes(self) -> None:
        assert validate_report(_GOOD) == []

    def test_missing_score_reported(self) -> None:
        errs = validate_report({"cost_usd": 0.1})
        assert any("score" in e for e in errs)

    def test_nan_score_rejected(self) -> None:
        errs = validate_report({"score": float("nan")})
        assert any("finite" in e for e in errs)

    def test_inf_score_rejected(self) -> None:
        errs = validate_report({"score": float("inf")})
        assert any("finite" in e for e in errs)

    def test_score_above_one_rejected(self) -> None:
        errs = validate_report({"score": 1.5})
        assert any("score" in e and "[0,1]" in e for e in errs)

    def test_negative_score_rejected(self) -> None:
        errs = validate_report({"score": -0.1})
        assert any("[0,1]" in e for e in errs)

    def test_score_zero_valid(self) -> None:
        assert validate_report({"score": 0.0}) == []

    def test_score_one_valid(self) -> None:
        assert validate_report({"score": 1.0}) == []

    def test_string_score_rejected(self) -> None:
        errs = validate_report({"score": "high"})
        assert any("score" in e for e in errs)

    def test_negative_cost_rejected(self) -> None:
        errs = validate_report({"score": 0.5, "cost_usd": -1.0})
        assert any("cost_usd" in e and ">= 0" in e for e in errs)

    def test_nan_latency_rejected(self) -> None:
        errs = validate_report({"score": 0.5, "latency_s": math.nan})
        assert any("latency_s" in e for e in errs)

    def test_negative_score_per_dollar_rejected(self) -> None:
        errs = validate_report({"score": 0.5, "score_per_dollar": -0.1})
        assert any("score_per_dollar" in e for e in errs)

    def test_advantage_ratio_negative_one_valid(self) -> None:
        # -1.0 is the sentinel for "unknown"
        assert validate_report({"score": 0.5, "advantage_ratio": -1.0}) == []

    def test_advantage_ratio_nan_rejected(self) -> None:
        errs = validate_report({"score": 0.5, "advantage_ratio": math.nan})
        assert any("advantage_ratio" in e for e in errs)

    def test_multiple_errors_all_reported(self) -> None:
        errs = validate_report({"score": math.nan, "cost_usd": -1.0})
        assert len(errs) >= 2


class TestRunGateValidation:
    """run_gate fails closed on malformed reports (C5.W2.T4)."""

    def test_malformed_new_fails_closed(self) -> None:
        passed, failures, _ = run_gate({"score": math.nan}, _GOOD)
        assert not passed
        assert any("[new]" in f for f in failures)

    def test_malformed_baseline_fails_closed(self) -> None:
        passed, failures, _ = run_gate(_GOOD, {"score": -0.5})
        assert not passed
        assert any("[baseline]" in f for f in failures)

    def test_missing_score_new_fails_closed(self) -> None:
        passed, failures, _ = run_gate({}, _GOOD)
        assert not passed
        assert any("score" in f for f in failures)

    def test_valid_reports_proceed_to_comparison(self) -> None:
        passed, _failures, diffs = run_gate(_GOOD, _GOOD)
        assert passed
        assert "score" in diffs

    def test_offending_path_in_failure_message(self) -> None:
        _, failures, _ = run_gate({"score": 1.5}, _GOOD)
        # Message must identify both the label and the field path
        assert any("[new]" in f and "score" in f for f in failures)

    def test_inf_cost_in_new_fails_closed(self) -> None:
        passed, failures, _ = run_gate({"score": 0.8, "cost_usd": float("inf")}, _GOOD)
        assert not passed
        assert any("cost_usd" in f for f in failures)
