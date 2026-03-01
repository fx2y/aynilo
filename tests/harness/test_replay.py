"""Tests: replay + diff helpers."""

from __future__ import annotations

import pytest

from harness.diff import diff_trace_rows
from harness.replay import load_run, resolve_replay
from harness.store import RunStore


@pytest.fixture()
def store(tmp_path: pytest.TempPathFactory) -> RunStore:  # type: ignore[override]
    return RunStore(tmp_path)  # type: ignore[arg-type]


def _populate(store: RunStore) -> str:
    run_id = store.new_run_id()
    meta = {
        "run_id": run_id,
        "dataset_ref": "tb@2.0",
        "agent_id": "oracle",
        "model_id": "gpt-4o",
        "seed": 0,
        "argv": ["harbor", "run", "-d", "tb@2.0"],
        "cwd": "/workspace",
        "harbor_version": "harbor 2.0.0",
        "sanitized_env": {"PATH": "/usr/bin", "SECRET_KEY": "***"},
        "image_refs": ["ghcr.io/aynilo/base@sha256:abc123"],
        "task_refs": ["tb@2.0/task_001"],
    }
    store.write_run_meta(run_id, meta)
    return run_id


class TestLoadRun:
    def test_load_returns_meta(self, store: RunStore) -> None:
        run_id = _populate(store)
        meta = load_run(run_id, store)
        assert meta["run_id"] == run_id
        assert meta["dataset_ref"] == "tb@2.0"

    def test_load_missing_raises(self, store: RunStore) -> None:
        with pytest.raises(FileNotFoundError):
            load_run("nonexistent_run_id", store)


class TestResolveReplay:
    def test_replay_has_required_keys(self, store: RunStore) -> None:
        run_id = _populate(store)
        replay = resolve_replay(run_id, store)
        for key in ("run_id", "dataset_ref", "agent_id", "model_id", "seed", "argv"):
            assert key in replay

    def test_replay_argv_matches_stored(self, store: RunStore) -> None:
        run_id = _populate(store)
        replay = resolve_replay(run_id, store)
        assert replay["argv"] == ["harbor", "run", "-d", "tb@2.0"]

    # C2.W3.T8: full replay context
    def test_replay_has_full_context(self, store: RunStore) -> None:
        run_id = _populate(store)
        replay = resolve_replay(run_id, store)
        assert replay["cwd"] == "/workspace"
        assert replay["harbor_version"] == "harbor 2.0.0"
        assert replay["sanitized_env"] == {"PATH": "/usr/bin", "SECRET_KEY": "***"}
        assert replay["image_refs"] == ["ghcr.io/aynilo/base@sha256:abc123"]
        assert replay["task_refs"] == ["tb@2.0/task_001"]

    def test_replay_missing_optional_fields_returns_none(self, store: RunStore) -> None:
        """Older run.json without full context keys returns None for missing fields."""
        run_id = store.new_run_id()
        store.write_run_meta(
            run_id, {"run_id": run_id, "dataset_ref": "tb@1.0", "agent_id": "a", "model_id": "m"}
        )
        replay = resolve_replay(run_id, store)
        assert replay["cwd"] is None
        assert replay["harbor_version"] is None
        assert replay["image_refs"] is None


class TestDiffTraceRows:
    def test_identical_rows_no_diff(self) -> None:
        rows = [{"step": 0, "task_id": "t1", "t": 123.0}]
        assert diff_trace_rows(rows, rows) == []

    def test_t_normalized_to_zero(self) -> None:
        a = [{"step": 0, "t": 100.0, "task_id": "t1"}]
        b = [{"step": 0, "t": 999.0, "task_id": "t1"}]
        assert diff_trace_rows(a, b) == []

    def test_trace_id_stripped(self) -> None:
        a = [{"step": 0, "trace_id": "abc", "task_id": "t1"}]
        b = [{"step": 0, "trace_id": "xyz", "task_id": "t1"}]
        assert diff_trace_rows(a, b) == []

    def test_meta_stripped(self) -> None:
        a = [{"step": 0, "meta": {"x": 1}, "task_id": "t1"}]
        b = [{"step": 0, "meta": {"x": 9}, "task_id": "t1"}]
        assert diff_trace_rows(a, b) == []

    def test_semantic_diff_detected(self) -> None:
        a = [{"step": 0, "task_id": "t1"}]
        b = [{"step": 0, "task_id": "t2"}]
        diffs = diff_trace_rows(a, b)
        assert len(diffs) == 1
        assert diffs[0]["step"] == 0

    def test_length_mismatch_reported(self) -> None:
        a = [{"step": 0}]
        b = [{"step": 0}, {"step": 1}]
        diffs = diff_trace_rows(a, b)
        assert any("length_mismatch" in d for d in diffs)

    def test_empty_both(self) -> None:
        assert diff_trace_rows([], []) == []
