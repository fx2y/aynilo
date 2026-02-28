"""Tests: judge/drift.py - load_sentinels, run_sentinels, assert_drift, Pearson."""

from __future__ import annotations

import asyncio
import json
import math
from pathlib import Path

import pytest

from contracts.judge import LLMJudgeConfig
from judge.abi import StubJudgeAdapter
from judge.drift import assert_drift, load_sentinels, run_sentinels

_CFG = LLMJudgeConfig(model="stub", rubric_id="rubric/v1", n=1)

_GOOD_JSON = '{"score":1.0,"rationale_short":"ok","evidence":[],"tags":[]}'

SENTINEL_FIXTURE = Path(__file__).parent.parent.parent / "sentinels" / "v1.jsonl"


class TestLoadSentinels:
    def test_loads_real_fixture(self) -> None:
        rows = load_sentinels(SENTINEL_FIXTURE)
        assert len(rows) >= 1
        for row in rows:
            assert "id" in row
            assert "expected_score" in row

    def test_missing_field_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.jsonl"
        bad.write_text('{"prompt":"hi"}\n')  # missing id + expected_score
        with pytest.raises(ValueError, match="missing"):
            load_sentinels(bad)

    def test_empty_lines_skipped(self, tmp_path: Path) -> None:
        f = tmp_path / "s.jsonl"
        f.write_text('\n{"id":"s1","prompt":"x","answer":"y","expected_score":1.0}\n\n')
        rows = load_sentinels(f)
        assert len(rows) == 1


class TestRunSentinels:
    def test_returns_one_score_per_sentinel(self, tmp_path: Path) -> None:
        f = tmp_path / "s.jsonl"
        f.write_text(
            json.dumps({"id": "s1", "prompt": "p", "answer": "a", "expected_score": 1.0})
            + "\n"
            + json.dumps({"id": "s2", "prompt": "q", "answer": "b", "expected_score": 1.0})
            + "\n"
        )
        sentinels = load_sentinels(f)
        scores = asyncio.run(run_sentinels(StubJudgeAdapter(_GOOD_JSON), sentinels, _CFG))
        assert len(scores) == 2
        assert all(isinstance(s, float) for s in scores)


class TestAssertDrift:
    def test_no_drift_passes(self) -> None:
        scores = [1.0, 1.0, 1.0, 1.0, 1.0]
        expected = [1.0, 1.0, 1.0, 1.0, 1.0]
        report = assert_drift(scores, expected, max_stdev=0.05, min_corr=0.98)
        assert "stdev" in report
        assert report["stdev"] == 0.0

    def test_high_stdev_raises(self) -> None:
        scores = [0.0, 1.0, 0.0, 1.0, 0.0]
        expected = [1.0, 1.0, 1.0, 1.0, 1.0]
        with pytest.raises(AssertionError, match="stdev"):
            assert_drift(scores, expected, max_stdev=0.05, min_corr=0.0)

    def test_low_corr_raises(self) -> None:
        scores = [1.0, 0.0, 1.0, 0.0, 1.0]
        expected = [0.0, 1.0, 0.0, 1.0, 0.0]
        with pytest.raises(AssertionError, match="corr"):
            assert_drift(scores, expected, max_stdev=1.0, min_corr=0.98)

    def test_returns_metrics_on_pass(self) -> None:
        report = assert_drift([1.0, 1.0], [1.0, 1.0], max_stdev=0.05, min_corr=0.0)
        assert "stdev" in report
        assert "corr" in report

    def test_nan_corr_on_constant_expected(self) -> None:
        # All-same expected → denominator=0 → NaN correlation → no corr check triggered.
        report = assert_drift([1.0, 1.0, 1.0], [1.0, 1.0, 1.0], max_stdev=0.05, min_corr=0.98)
        assert math.isnan(report["corr"])
