"""Tests: episode emitter determinism + JSONL output (C4.W3.T2)."""

from __future__ import annotations

import json
from typing import Any

from contracts.rollout import RolloutEpisode, RolloutStep
from envs.rollout_emit import (
    _episode_id,
    emit_episode,
    episode_to_jsonl_line,
    rows_to_steps,
)

_CTX: dict[str, str] = {
    "ex_id": "ex/001",
    "agent_id": "oracle",
    "model_id": "gpt-4o",
    "task_id": "task_001",
    "task_version": "v1",
}

_RAW_EVENTS: list[dict[str, Any]] = [
    {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": None},
    {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 1.0},
]


class TestEmitEpisodeStructure:
    def test_returns_rollout_episode(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert isinstance(ep, RolloutEpisode)

    def test_ex_id_preserved(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.ex_id == "ex/001"

    def test_steps_match_event_count(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert len(ep.steps) == len(_RAW_EVENTS)

    def test_step_indices_sequential(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert [s.t for s in ep.steps] == list(range(len(_RAW_EVENTS)))

    def test_final_reward_from_last_step(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.final_reward == 1.0

    def test_episode_id_set(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.episode_id
        assert len(ep.episode_id) == 16

    def test_done_reason_default_ok(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.done_reason == "ok"

    def test_done_reason_from_raw(self) -> None:
        events = [{"task_id": "t", "task_version": "v1", "done_reason": "max_turns"}]
        ep = emit_episode(events, **{**_CTX, "task_id": "t"})
        assert ep.done_reason == "max_turns"

    def test_last_step_is_done(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.steps[-1].done is True

    def test_non_last_steps_not_done(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.steps[0].done is False

    def test_cfg_sha_in_info(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX, cfg_sha="abc123")
        assert ep.info.get("cfg_sha") == "abc123"

    def test_parent_episode_id_default_empty(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.parent_episode_id == ""

    def test_parent_episode_id_propagated(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id="parent_abc")
        assert ep.parent_episode_id == "parent_abc"


class TestEmitEpisodeDeterminism:
    def test_same_input_same_episode_id(self) -> None:
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep1.episode_id == ep2.episode_id

    def test_different_input_different_episode_id(self) -> None:
        events2 = [{"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 0.5}]
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(events2, **_CTX)
        assert ep1.episode_id != ep2.episode_id

    def test_emitter_output_deterministic_under_repeated_calls(self) -> None:
        """Emitter output is deterministic under repeated same input runs (done_criteria)."""
        results = [emit_episode(_RAW_EVENTS, **_CTX).model_dump(mode="json") for _ in range(3)]
        assert results[0] == results[1] == results[2]


class TestEpisodeToJSONL:
    def test_returns_valid_json(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        line = episode_to_jsonl_line(ep)
        obj = json.loads(line)
        assert isinstance(obj, dict)

    def test_jsonl_contains_episode_id(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        line = episode_to_jsonl_line(ep)
        assert "episode_id" in json.loads(line)

    def test_jsonl_deterministic(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert episode_to_jsonl_line(ep) == episode_to_jsonl_line(ep)


class TestRowsToSteps:
    def test_empty_rows(self) -> None:
        assert rows_to_steps([]) == []

    def test_step_count(self) -> None:
        from harness.normalize import normalize_harbor_run

        rows = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        steps = rows_to_steps(rows)
        assert len(steps) == 2

    def test_steps_are_rollout_step(self) -> None:
        from harness.normalize import normalize_harbor_run

        rows = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        steps = rows_to_steps(rows)
        assert all(isinstance(s, RolloutStep) for s in steps)


class TestEpisodeIDFunction:
    def test_episode_id_excludes_itself(self) -> None:
        d1 = {"ex_id": "x", "steps": [], "episode_id": "ignored"}
        d2 = {"ex_id": "x", "steps": [], "episode_id": "different"}
        # episode_id field is stripped before hashing
        assert _episode_id(d1) == _episode_id(d2)

    def test_episode_id_16_chars(self) -> None:
        assert len(_episode_id({"ex_id": "x"})) == 16
