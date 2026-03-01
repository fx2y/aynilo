"""Tests: RolloutEpisode/RolloutStep contract + backcompat golden."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from contracts.rollout import RolloutEpisode, RolloutStep

EXAMPLES_DIR = Path(__file__).parent.parent.parent / "examples"


class TestRolloutStep:
    def test_minimal(self) -> None:
        step = RolloutStep(t=0)
        assert step.t == 0
        assert step.reward == 0.0
        assert step.done is False
        assert step.done_reason is None
        assert step.obs == {}
        assert step.act == {}
        assert step.info == {}

    def test_full_fields(self) -> None:
        step = RolloutStep(
            t=2,
            obs={"stdout": "ok"},
            act={"cmd": "run"},
            reward=1.0,
            done=True,
            done_reason="ok",
            info={"tokens_in": 10},
        )
        assert step.done_reason == "ok"
        assert step.reward == 1.0

    def test_frozen(self) -> None:
        step = RolloutStep(t=0)
        with pytest.raises(ValidationError):
            step.reward = 1.0  # type: ignore[misc]

    def test_invalid_done_reason(self) -> None:
        with pytest.raises(ValidationError):
            RolloutStep(t=0, done_reason="bad_reason")  # type: ignore[arg-type]

    def test_all_done_reasons_valid(self) -> None:
        for reason in ("ok", "max_turns", "max_tokens", "timeout", "error"):
            step = RolloutStep(t=0, done=True, done_reason=reason)  # type: ignore[arg-type]
            assert step.done_reason == reason


class TestRolloutEpisode:
    def test_minimal(self) -> None:
        ep = RolloutEpisode(ex_id="ex1")
        assert ep.ex_id == "ex1"
        assert ep.episode_id == ""
        assert ep.parent_episode_id == ""
        assert ep.steps == []
        assert ep.final_reward == 0.0
        assert ep.done_reason is None

    def test_with_steps(self) -> None:
        ep = RolloutEpisode(
            ex_id="ex1",
            steps=[RolloutStep(t=0), RolloutStep(t=1, done=True, done_reason="ok")],
            final_reward=1.0,
            done_reason="ok",
        )
        assert len(ep.steps) == 2
        assert ep.steps[-1].done_reason == "ok"

    def test_branch_via_parent_pointer(self) -> None:
        parent = RolloutEpisode(ex_id="ex1", final_reward=0.0, done_reason="error")
        branch = RolloutEpisode(
            ex_id="ex1",
            parent_episode_id="parent-ep-id",
            final_reward=1.0,
            done_reason="ok",
        )
        assert branch.parent_episode_id == "parent-ep-id"
        assert parent.parent_episode_id == ""

    def test_schema_version_present(self) -> None:
        ep = RolloutEpisode(ex_id="ex1")
        assert ep.schema_version == "0.1"

    def test_extra_forbidden(self) -> None:
        with pytest.raises(ValidationError):
            RolloutEpisode.model_validate({"ex_id": "x", "bogus": True})

    def test_roundtrip_golden(self) -> None:
        golden = EXAMPLES_DIR / "rollout.json"
        assert golden.exists(), "run `make gen`"
        raw = golden.read_text()
        parsed = RolloutEpisode.model_validate_json(raw)
        re_enc = json.dumps(parsed.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
        assert re_enc == raw
