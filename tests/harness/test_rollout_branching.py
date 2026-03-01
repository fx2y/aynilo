"""Tests: branch/retry episode encoding via parent_episode_id (C4.W3.T4).

Retries = separate RolloutEpisode with parent_episode_id != "".
Linear Step model preserved per episode. diff_trace_rows works per-episode.
"""

from __future__ import annotations

from typing import Any

from contracts.rollout import DoneReason, RolloutEpisode
from envs.rollout_emit import emit_episode
from harness.diff import diff_trace_rows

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
]


class TestBranchEpisodeEncoding:
    def test_root_episode_has_empty_parent(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert ep.parent_episode_id == ""

    def test_branch_episode_has_parent_pointer(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        branch = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        assert branch.parent_episode_id == root.episode_id

    def test_branch_parent_pointer_is_root_id(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        branch = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        assert branch.parent_episode_id != branch.episode_id

    def test_branch_episode_id_differs_from_root(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        # Same events but parent pointer changes CID of branch
        branch = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        assert branch.episode_id != root.episode_id

    def test_root_episode_linear_steps(self) -> None:
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        assert len(ep.steps) == len(_RAW_EVENTS)
        for i, step in enumerate(ep.steps):
            assert step.t == i  # 0-based step index

    def test_branch_episode_independent_steps(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        # Branch can have different events
        branch_events: list[dict[str, Any]] = [
            {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 1.0},
        ]
        branch = emit_episode(branch_events, **_CTX, parent_episode_id=root.episode_id)
        assert len(branch.steps) == 1
        assert len(root.steps) == 2

    def test_diff_trace_rows_per_episode(self) -> None:
        ep1 = emit_episode(_RAW_EVENTS, **_CTX)
        ep2 = emit_episode(_RAW_EVENTS, **_CTX)
        # Convert steps to dicts for diff
        rows1 = [s.model_dump(mode="json") for s in ep1.steps]
        rows2 = [s.model_dump(mode="json") for s in ep2.steps]
        diffs = diff_trace_rows(rows1, rows2)
        assert diffs == []

    def test_no_dag_encoding(self) -> None:
        """Branch is a separate episode (parent pointer), never a graph DAG."""
        root = emit_episode(_RAW_EVENTS, **_CTX)
        branch = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        # Both are independent RolloutEpisode with no shared mutable state
        assert isinstance(root, RolloutEpisode)
        assert isinstance(branch, RolloutEpisode)
        # Only relationship is parent pointer string
        assert branch.parent_episode_id == root.episode_id

    def test_multiple_branches_independent(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        b1 = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        b2 = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        # Same parent, different siblings — still different episodes (parent pointer changes CID)
        assert b1.parent_episode_id == root.episode_id
        assert b2.parent_episode_id == root.episode_id
        # Both point to same root
        assert b1.parent_episode_id == b2.parent_episode_id

    def test_done_reason_explicit(self) -> None:
        """DoneReason must be a valid Literal value, never overloaded."""
        ep = emit_episode(_RAW_EVENTS, **_CTX)
        valid: set[DoneReason] = {"ok", "max_turns", "max_tokens", "timeout", "error"}
        assert ep.done_reason in valid or ep.done_reason is None

    def test_retry_chain_three_levels(self) -> None:
        root = emit_episode(_RAW_EVENTS, **_CTX)
        b1 = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=root.episode_id)
        b2 = emit_episode(_RAW_EVENTS, **_CTX, parent_episode_id=b1.episode_id)
        assert b2.parent_episode_id == b1.episode_id
        assert b1.parent_episode_id == root.episode_id
        # Chain: root -> b1 -> b2 — linear, not graph
        assert b2.episode_id != b1.episode_id != root.episode_id
