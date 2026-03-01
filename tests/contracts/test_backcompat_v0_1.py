"""Backward-compat tests: v0.1 fixtures decode and re-encode stably."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from contracts.judge import JudgeSpec
from contracts.result import ResultSpec
from contracts.rollout import RolloutEpisode
from contracts.run import RunSpec
from contracts.task import TaskSpec
from contracts.taskset import TaskSetSpec
from contracts.trace import TraceSpec

EXAMPLES_DIR = Path(__file__).parent.parent.parent / "examples"

_SPECS: list[tuple[str, type[BaseModel]]] = [
    ("task", TaskSpec),
    ("run", RunSpec),
    ("judge", JudgeSpec),
    ("taskset", TaskSetSpec),
    ("trace", TraceSpec),
    ("result", ResultSpec),
    ("rollout", RolloutEpisode),
]


@pytest.mark.parametrize("name,cls", _SPECS, ids=[n for n, _ in _SPECS])
def test_example_roundtrip(name: str, cls: type[BaseModel]) -> None:
    """Load example fixture, parse, re-serialize, assert identical bytes."""
    path = EXAMPLES_DIR / f"{name}.json"
    assert path.exists(), f"Missing example: {path} — run `make gen`"
    raw = path.read_text()
    parsed = cls.model_validate_json(raw)
    re_encoded = json.dumps(parsed.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
    assert re_encoded == raw, f"Roundtrip failed for {name}"
