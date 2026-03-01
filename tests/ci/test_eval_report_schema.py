"""Tests: EvalReport schema validation + stable diff (C5.W2.T2, C5.K3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from envs.reporting import EvalReport, write_report

_SCHEMAS = Path(__file__).parent.parent.parent / "schemas"


class TestEvalReportModel:
    def test_minimal_construct(self) -> None:
        r = EvalReport(model="m", score=0.8)
        assert r.score == 0.8
        assert r.cost_usd == 0.0
        assert r.ts != ""  # auto-filled

    def test_score_per_dollar_derived(self) -> None:
        r = EvalReport(model="m", score=0.8, cost_usd=0.4)
        assert r.score_per_dollar == pytest.approx(2.0)

    def test_score_per_sec_derived(self) -> None:
        r = EvalReport(model="m", score=0.5, latency_s=2.0)
        assert r.score_per_sec == pytest.approx(0.25)

    def test_zero_cost_no_divide(self) -> None:
        r = EvalReport(model="m", score=0.9, cost_usd=0.0)
        assert r.score_per_dollar == 0.0

    def test_zero_latency_no_divide(self) -> None:
        r = EvalReport(model="m", score=0.9, latency_s=0.0)
        assert r.score_per_sec == 0.0

    def test_ts_provided_preserved(self) -> None:
        r = EvalReport(model="m", score=0.5, ts="2025-01-01T00:00:00Z")
        assert r.ts == "2025-01-01T00:00:00Z"

    def test_stable_field_order(self) -> None:
        r = EvalReport(model="m", score=0.7)
        data = r.model_dump()
        keys = list(data.keys())
        # model and score always present; sorted by model_dump order
        assert "model" in keys and "score" in keys

    def test_extra_fields_forbidden(self) -> None:
        with pytest.raises(ValueError):
            EvalReport(model="m", score=0.5, unknown_field="x")  # type: ignore[call-arg]

    def test_frozen(self) -> None:
        from pydantic import ValidationError

        r = EvalReport(model="m", score=0.5)
        with pytest.raises((ValidationError, AttributeError)):
            r.score = 1.0  # type: ignore[misc]

    def test_all_fields_present(self) -> None:
        r = EvalReport(
            model="gpt-4",
            score=0.9,
            cost_usd=0.01,
            latency_s=5.0,
            rollout_count=100,
            config_hash="abc123",
            env_hash="def456",
        )
        d = r.model_dump()
        for f in (
            "model",
            "score",
            "cost_usd",
            "latency_s",
            "rollout_count",
            "config_hash",
            "env_hash",
            "ts",
            "score_per_dollar",
            "score_per_sec",
        ):
            assert f in d


class TestWriteReport:
    def test_writes_json(self, tmp_path: Path) -> None:
        r = EvalReport(model="m", score=0.5, ts="2025-01-01T00:00:00Z")
        out = tmp_path / "report.json"
        write_report(r, out)
        assert out.exists()
        data = json.loads(out.read_text())
        assert data["score"] == 0.5

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        r = EvalReport(model="m", score=0.5, ts="2025-01-01T00:00:00Z")
        out = tmp_path / "eval_reports" / "run1" / "step_500.json"
        write_report(r, out)
        assert out.exists()

    def test_sort_keys_stable(self, tmp_path: Path) -> None:
        r1 = EvalReport(model="m", score=0.5, ts="2025-01-01T00:00:00Z")
        r2 = EvalReport(model="m", score=0.5, ts="2025-01-01T00:00:00Z")
        out1 = tmp_path / "r1.json"
        out2 = tmp_path / "r2.json"
        write_report(r1, out1)
        write_report(r2, out2)
        assert out1.read_text() == out2.read_text()

    def test_roundtrip(self, tmp_path: Path) -> None:
        r = EvalReport(
            model="m",
            score=0.7,
            cost_usd=0.05,
            latency_s=3.0,
            rollout_count=50,
            ts="2025-01-01T00:00:00Z",
        )
        out = tmp_path / "rpt.json"
        write_report(r, out)
        loaded = EvalReport.model_validate(json.loads(out.read_text()))
        assert loaded.score == r.score
        assert loaded.cost_usd == r.cost_usd


class TestEvalReportSchema:
    def test_schema_file_exists(self) -> None:
        assert (_SCHEMAS / "EvalReport.json").exists()

    def test_schema_valid_json(self) -> None:
        data = json.loads((_SCHEMAS / "EvalReport.json").read_text())
        assert data["title"] == "EvalReport"

    def test_schema_has_required_fields(self) -> None:
        schema = json.loads((_SCHEMAS / "EvalReport.json").read_text())
        props = schema["properties"]
        for field in (
            "model",
            "score",
            "cost_usd",
            "latency_s",
            "score_per_dollar",
            "score_per_sec",
        ):
            assert field in props, f"missing {field}"

    def test_schema_matches_model(self) -> None:
        schema_file = json.loads((_SCHEMAS / "EvalReport.json").read_text())
        live_schema = EvalReport.model_json_schema()
        assert schema_file == live_schema
