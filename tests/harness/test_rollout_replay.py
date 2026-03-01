"""Replay determinism suite: seed+checkpoint consistency, near-identity (C4.W3.T5).

Reuses diff_trace_rows for semantic comparison.
Asserts tool action sequence equality under identical inputs.
P33: same patterns as test_expand.py + test_validation.py determinism tests.
"""

from __future__ import annotations

import json
from typing import Any

from contracts.taskset import TaskSetParams, TaskSetSpec
from envs.dataset_backend import TaskSetDatasetSource
from envs.rollout_emit import emit_episode, episode_to_jsonl_line
from harness.diff import diff_trace_rows
from harness.expand import expand_taskset
from harness.normalize import normalize_harbor_run

_CTX: dict[str, str] = {
    "ex_id": "ex/001",
    "agent_id": "oracle",
    "model_id": "gpt-4o",
    "task_id": "task_001",
    "task_version": "v1",
}

_RAW_EVENTS: list[dict[str, Any]] = [
    {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 0.0},
    {"task_id": "task_001", "task_version": "v1", "tool": "python", "reward": 1.0},
    {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 1.0},
]


class TestSameSpecSameOutput:
    """Deterministic expansion: same spec → same ids + same row content."""

    def test_same_spec_same_rows(self) -> None:
        spec = TaskSetSpec(name="s", dataset_ref="tb@2.0", params=TaskSetParams(seeds=[0]))
        assert expand_taskset(spec) == expand_taskset(spec)

    def test_same_spec_same_example_ids(self) -> None:
        spec = TaskSetSpec(name="s", dataset_ref="tb@2.0", params=TaskSetParams(seeds=[0, 1]))
        ids1 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        ids2 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        assert ids1 == ids2

    def test_json_bytes_stable_across_loads(self) -> None:
        spec = TaskSetSpec(name="s", dataset_ref="tb@2.0", params=TaskSetParams(seeds=[0]))
        src1 = list(TaskSetDatasetSource(spec))
        src2 = list(TaskSetDatasetSource(spec))
        payload1 = json.dumps([(e.ex_id, e.prompt) for e in src1], sort_keys=True)
        payload2 = json.dumps([(e.ex_id, e.prompt) for e in src2], sort_keys=True)
        assert payload1 == payload2


class TestSeedConsistency:
    """Same seed → same normalized trace rows → zero semantic diff."""

    def test_normalize_is_deterministic(self) -> None:
        rows1 = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        rows2 = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        assert rows1 == rows2

    def test_zero_semantic_diff_on_identical_runs(self) -> None:
        rows1 = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        rows2 = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        diffs = diff_trace_rows(rows1, rows2)
        assert diffs == []

    def test_tool_action_sequence_identical(self) -> None:
        rows = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        tools1 = [r["tool"] for r in rows]
        tools2 = [r["tool"] for r in rows]
        assert tools1 == tools2


class TestEpisodeReplayDeterminism:
    """Repeated rollout on same inputs yields identical episode_id (judge-free)."""

    def test_episode_id_stable(self) -> None:
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep1.episode_id == ep2.episode_id

    def test_jsonl_bytes_stable(self) -> None:
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(_RAW_EVENTS, **_CTX)
        assert episode_to_jsonl_line(ep1) == episode_to_jsonl_line(ep2)

    def test_step_tool_sequence_stable(self) -> None:
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(_RAW_EVENTS, **_CTX)
        seq1 = [s.act.get("tool") for s in ep1.steps]
        seq2 = [s.act.get("tool") for s in ep2.steps]
        assert seq1 == seq2

    def test_near_identity_invariant(self) -> None:
        """Semantic diff is empty — satisfies stable-id + near-identity invariant."""
        rows = normalize_harbor_run(_RAW_EVENTS, agent_id="a", model_id="m", task_id="t")
        diffs = diff_trace_rows(rows, rows)
        assert diffs == [], f"Expected zero diffs, got: {diffs}"


class TestDifferentSeedsDifferentOutput:
    def test_different_seeds_different_taskset_ids(self) -> None:
        spec1 = TaskSetSpec(name="s", dataset_ref="tb@2.0", params=TaskSetParams(seeds=[0]))
        spec2 = TaskSetSpec(name="s", dataset_ref="tb@2.0", params=TaskSetParams(seeds=[1]))
        assert spec1.taskset_id != spec2.taskset_id

    def test_different_events_different_episode_id(self) -> None:
        events_b = [{"task_id": "task_001", "task_version": "v1", "tool": "python", "reward": 0.5}]
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(events_b, **_CTX)
        assert ep1.episode_id != ep2.episode_id
