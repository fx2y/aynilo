"""Tests: Harbor -> trace row normalization."""

from __future__ import annotations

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
