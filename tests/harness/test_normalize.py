"""Tests: Harbor -> trace row normalization."""

from __future__ import annotations

import pytest

from harness.normalize import normalize_harbor_run, trace_row_from_event

_CTX = dict(
    task_id="task_001",
    task_version="v1",
    agent_id="oracle",
    model_id="gpt-4o",
)


class TestTraceRowFromEvent:
    def test_required_fields_present(self) -> None:
        row = trace_row_from_event({"tool": "bash"}, step=0, **_CTX)
        for key in ("task_id", "task_version", "agent_id", "model_id", "step"):
            assert key in row

    def test_step_index(self) -> None:
        row = trace_row_from_event({}, step=17, **_CTX)
        assert row["step"] == 17

    def test_tool_mapped(self) -> None:
        row = trace_row_from_event({"tool": "bash"}, step=0, **_CTX)
        assert row["tool"] == "bash"

    def test_missing_tool_is_none(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        assert row["tool"] is None

    def test_reward_none_by_default(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        assert row["reward"] is None

    def test_reward_mapped(self) -> None:
        row = trace_row_from_event({"reward": 1.0}, step=0, **_CTX)
        assert row["reward"] == 1.0

    def test_out_ref_mapped(self) -> None:
        row = trace_row_from_event({"out_ref": "artifacts/t/0.log"}, step=0, **_CTX)
        assert row["out_ref"] == "artifacts/t/0.log"

    def test_ids_match_ctx(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        assert row["task_id"] == "task_001"
        assert row["agent_id"] == "oracle"
        assert row["model_id"] == "gpt-4o"

    # C2.W3.T5: full event preserved under 'raw'
    def test_raw_field_present(self) -> None:
        event = {"tool": "bash", "extra_field": "keep_me", "reward": 0.5}
        row = trace_row_from_event(event, step=0, **_CTX)
        assert "raw" in row
        assert row["raw"] is event

    def test_raw_preserves_unknown_keys(self) -> None:
        event = {"tool": "bash", "custom_key": {"nested": True}, "task_id": "task_001"}
        row = trace_row_from_event(event, step=0, **_CTX)
        assert row["raw"]["custom_key"] == {"nested": True}

    # C2.W3.T6: event fields take priority over params; fail fast if absent
    def test_event_task_id_overrides_param(self) -> None:
        event = {"task_id": "event_task", "task_version": "v2"}
        row = trace_row_from_event(event, step=0, **_CTX)
        assert row["task_id"] == "event_task"
        assert row["task_version"] == "v2"

    def test_fallback_to_param_task_id(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        assert row["task_id"] == "task_001"

    def test_missing_task_id_raises(self) -> None:
        with pytest.raises(ValueError, match="task_id"):
            trace_row_from_event({}, step=0, agent_id="oracle", model_id="gpt-4o")


class TestNormalizeHarborRun:
    def test_empty_events(self) -> None:
        rows = normalize_harbor_run([], **_CTX)
        assert rows == []

    def test_step_indices_sequential(self) -> None:
        events = [{"tool": "bash"}, {"tool": "python"}, {}]
        rows = normalize_harbor_run(events, **_CTX)
        assert [r["step"] for r in rows] == [0, 1, 2]

    def test_all_rows_have_required_fields(self) -> None:
        events = [{}, {}]
        rows = normalize_harbor_run(events, **_CTX)
        for row in rows:
            assert "task_id" in row
            assert "agent_id" in row

    def test_length_preserved(self) -> None:
        events = [{"tool": "bash"} for _ in range(5)]
        rows = normalize_harbor_run(events, **_CTX)
        assert len(rows) == 5

    def test_all_rows_have_raw_field(self) -> None:
        events = [{"tool": "bash", "x": 1}, {"tool": "python"}]
        rows = normalize_harbor_run(events, **_CTX)
        for i, row in enumerate(rows):
            assert "raw" in row
            assert row["raw"] is events[i]

    def test_event_task_id_per_row(self) -> None:
        events = [
            {"task_id": "t1", "task_version": "v1"},
            {"task_id": "t2", "task_version": "v2"},
        ]
        rows = normalize_harbor_run(events, agent_id="a", model_id="m")
        assert rows[0]["task_id"] == "t1"
        assert rows[1]["task_id"] == "t2"
