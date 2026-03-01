"""Tests: difficulty buffer config in rl.toml (C5.W5.T3).

Validates that online_difficulty_filtering is enabled with conservative defaults.
Advantage ratio should improve without destabilizing reward distribution.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

_RL_TOML = Path(__file__).parent.parent.parent / "experiments" / "c5" / "rl.toml"


def _load() -> dict:
    with _RL_TOML.open("rb") as f:
        return tomllib.load(f)


class TestDifficultyBufferConfig:
    def test_orchestrator_buffer_section_present(self) -> None:
        cfg = _load()
        assert "buffer" in cfg["orchestrator"], "Missing [orchestrator.buffer] section"

    def test_online_difficulty_filtering_enabled(self) -> None:
        cfg = _load()
        buf = cfg["orchestrator"]["buffer"]
        assert buf["online_difficulty_filtering"] is True

    def test_min_score_conservative(self) -> None:
        cfg = _load()
        buf = cfg["orchestrator"]["buffer"]
        # Conservative: min_score > 0 (not trivial tasks) and < 0.5
        assert 0.0 < buf["min_score"] < 0.5, f"min_score not conservative: {buf['min_score']}"

    def test_max_score_conservative(self) -> None:
        cfg = _load()
        buf = cfg["orchestrator"]["buffer"]
        # Conservative: max_score > 0.5 (not trivially easy) and < 1.0 (not solved)
        assert 0.5 < buf["max_score"] < 1.0, f"max_score not conservative: {buf['max_score']}"

    def test_min_max_score_valid_range(self) -> None:
        cfg = _load()
        buf = cfg["orchestrator"]["buffer"]
        assert buf["min_score"] < buf["max_score"], "min_score must be < max_score"

    def test_oversampling_factor_gte_one(self) -> None:
        cfg = _load()
        buf = cfg["orchestrator"]["buffer"]
        assert buf["oversampling_factor"] >= 1.0

    def test_rl_toml_still_parses(self) -> None:
        cfg = _load()
        assert "orchestrator" in cfg
        assert "training" in cfg
        assert "sentinel" in cfg
