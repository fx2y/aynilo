"""Tests: committed baseline reports — schema validation + commitedness (C5.W3.T1).

Baselines are versioned artifacts: must be valid EvalReport JSON and present in repo.
Gate refuses to run if baseline files are absent or malformed.
"""

from __future__ import annotations

import json
from pathlib import Path

_CI = Path(__file__).parent.parent.parent / "ci"
_BASE = _CI / "baseline_base.json"
_LAST_GOOD = _CI / "baseline_last_good.json"

_REQUIRED_FIELDS = {
    "model",
    "score",
    "cost_usd",
    "latency_s",
    "score_per_dollar",
    "score_per_sec",
    "advantage_ratio",
    "ts",
}


def _load(path: Path) -> dict:
    assert path.exists(), f"Baseline missing: {path}"
    return json.loads(path.read_text())


class TestBaselineBaseFile:
    def test_file_exists(self) -> None:
        assert _BASE.exists()

    def test_is_valid_json(self) -> None:
        data = json.loads(_BASE.read_text())
        assert isinstance(data, dict)

    def test_required_fields_present(self) -> None:
        data = _load(_BASE)
        for field in _REQUIRED_FIELDS:
            assert field in data, f"baseline_base.json missing: {field}"

    def test_score_in_range(self) -> None:
        data = _load(_BASE)
        assert 0.0 <= float(data["score"]) <= 1.0

    def test_model_is_string(self) -> None:
        data = _load(_BASE)
        assert isinstance(data["model"], str)
        assert len(data["model"]) > 0

    def test_validate_report_passes(self) -> None:
        from tools.metric_gate import validate_report

        data = _load(_BASE)
        errs = validate_report(data)
        assert errs == [], f"baseline_base.json invalid: {errs}"

    def test_ts_is_nonempty_string(self) -> None:
        data = _load(_BASE)
        assert isinstance(data["ts"], str)
        assert len(data["ts"]) >= 10  # at least "YYYY-MM-DD"


class TestBaselineLastGoodFile:
    def test_file_exists(self) -> None:
        assert _LAST_GOOD.exists()

    def test_is_valid_json(self) -> None:
        data = json.loads(_LAST_GOOD.read_text())
        assert isinstance(data, dict)

    def test_required_fields_present(self) -> None:
        data = _load(_LAST_GOOD)
        for field in _REQUIRED_FIELDS:
            assert field in data, f"baseline_last_good.json missing: {field}"

    def test_score_in_range(self) -> None:
        data = _load(_LAST_GOOD)
        assert 0.0 <= float(data["score"]) <= 1.0

    def test_validate_report_passes(self) -> None:
        from tools.metric_gate import validate_report

        data = _load(_LAST_GOOD)
        errs = validate_report(data)
        assert errs == [], f"baseline_last_good.json invalid: {errs}"

    def test_last_good_score_gte_base(self) -> None:
        base = _load(_BASE)
        lg = _load(_LAST_GOOD)
        assert float(lg["score"]) >= float(base["score"]), (
            "last_good baseline must have score >= base baseline"
        )
