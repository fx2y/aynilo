"""Tests: advantage_ratio health metric in EvalReport (C5.W2.T5).

advantage_ratio: -1.0 = unknown/unavailable; >=0.0 = measured ratio.
Gate/report surfaces low-advantage warning without breaking non-training tests.
"""

from __future__ import annotations

import pytest

from envs.reporting import _UNKNOWN, EvalReport, write_report


class TestAdvantageRatioField:
    def test_default_is_unknown(self) -> None:
        r = EvalReport(model="m", score=0.5)
        assert r.advantage_ratio == _UNKNOWN

    def test_explicit_unknown(self) -> None:
        r = EvalReport(model="m", score=0.5, advantage_ratio=-1.0)
        assert r.advantage_ratio == -1.0

    def test_measured_ratio_stored(self) -> None:
        r = EvalReport(model="m", score=0.5, advantage_ratio=0.75)
        assert r.advantage_ratio == pytest.approx(0.75)

    def test_zero_advantage_stored(self) -> None:
        r = EvalReport(model="m", score=0.5, advantage_ratio=0.0)
        assert r.advantage_ratio == pytest.approx(0.0)

    def test_advantage_ratio_in_dump(self) -> None:
        r = EvalReport(model="m", score=0.5, advantage_ratio=0.6)
        d = r.model_dump()
        assert "advantage_ratio" in d
        assert d["advantage_ratio"] == pytest.approx(0.6)

    def test_unknown_does_not_affect_score_per_dollar(self) -> None:
        r = EvalReport(model="m", score=0.8, cost_usd=0.1, latency_s=5.0)
        assert r.score_per_dollar == pytest.approx(8.0, rel=1e-5)

    def test_write_report_includes_advantage_ratio(self, tmp_path) -> None:
        import json

        r = EvalReport(model="m", score=0.5, advantage_ratio=0.42)
        p = tmp_path / "report.json"
        write_report(r, p)
        data = json.loads(p.read_text())
        assert "advantage_ratio" in data
        assert data["advantage_ratio"] == pytest.approx(0.42)

    def test_low_advantage_detectable(self) -> None:
        """Collapse early warning: advantage_ratio close to 0 is detectable."""
        r = EvalReport(model="m", score=0.5, advantage_ratio=0.01)
        assert r.advantage_ratio < 0.1  # surfaceable in gate logic

    def test_high_advantage_detectable(self) -> None:
        r = EvalReport(model="m", score=0.9, advantage_ratio=0.95)
        assert r.advantage_ratio > 0.9

    def test_frozen_model(self) -> None:
        from pydantic import ValidationError

        r = EvalReport(model="m", score=0.5)
        with pytest.raises((ValidationError, TypeError)):
            r.advantage_ratio = 0.5  # type: ignore[misc]
