"""Tests: adapter parity measurement (ParityReport model + run_parity_experiment)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from adapters._template.parity import ParityReport, run_parity_experiment


class TestParityReport:
    def _report(self, **kw: object) -> ParityReport:
        defaults: dict[str, object] = dict(
            adapter="test",
            dataset_path="/tasks/test",
            seeds=(0, 1),
            resolved_mean=0.75,
            resolved_std=0.05,
            per_seed=(0.7, 0.8),
        )
        defaults.update(kw)
        return ParityReport(**defaults)  # type: ignore[arg-type]

    def test_fields_accessible(self) -> None:
        r = self._report()
        assert r.adapter == "test"
        assert r.resolved_mean == 0.75
        assert r.per_seed == (0.7, 0.8)

    def test_frozen(self) -> None:
        r = self._report()
        with pytest.raises(ValidationError):
            r.resolved_mean = 0.9  # type: ignore[misc]

    def test_extra_forbidden(self) -> None:
        with pytest.raises(ValidationError):
            ParityReport.model_validate(
                {
                    "adapter": "x",
                    "dataset_path": "/p",
                    "seeds": (0,),
                    "resolved_mean": 0.5,
                    "resolved_std": 0.0,
                    "per_seed": (0.5,),
                    "bogus": True,
                }
            )

    def test_zero_seeds_edge(self) -> None:
        r = self._report(seeds=(), per_seed=(), resolved_mean=0.0, resolved_std=0.0)
        assert r.seeds == ()
        assert r.per_seed == ()


class TestRunParityExperiment:
    def test_returns_parity_report(self, tmp_path: Path) -> None:
        with patch("adapters._template.parity._tb_resolved_rate", return_value=1.0):
            report = run_parity_experiment("bench", tmp_path, seeds=(0, 1))
        assert isinstance(report, ParityReport)
        assert report.resolved_mean == 1.0
        assert report.resolved_std == 0.0
        assert report.per_seed == (1.0, 1.0)

    def test_mean_std_computed_correctly(self, tmp_path: Path) -> None:
        rates = [0.6, 0.8, 1.0]
        with patch("adapters._template.parity._tb_resolved_rate", side_effect=rates):
            report = run_parity_experiment("bench", tmp_path, seeds=(0, 1, 2))
        assert abs(report.resolved_mean - 0.8) < 1e-9

    def test_adapter_label_stored(self, tmp_path: Path) -> None:
        with patch("adapters._template.parity._tb_resolved_rate", return_value=0.0):
            report = run_parity_experiment("mybench", tmp_path, seeds=(0,))
        assert report.adapter == "mybench"

    def test_dataset_path_stored(self, tmp_path: Path) -> None:
        with patch("adapters._template.parity._tb_resolved_rate", return_value=0.0):
            report = run_parity_experiment("x", tmp_path, seeds=(0,))
        assert report.dataset_path == str(tmp_path)
