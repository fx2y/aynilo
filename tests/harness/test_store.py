"""Tests: RunStore - run dir layout + eager writes."""

from __future__ import annotations

import pytest

from harness.store import RunStore


@pytest.fixture()
def store(tmp_path: pytest.TempPathFactory) -> RunStore:  # type: ignore[override]
    return RunStore(tmp_path)  # type: ignore[arg-type]


class TestRunStoreLayout:
    def test_write_run_meta_creates_dirs(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        d = store.run_dir(run_id)
        assert (d / "run.json").exists()
        assert (d / "raw").is_dir()
        assert (d / "artifacts").is_dir()

    def test_write_run_meta_content(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        meta = {"run_id": run_id, "seed": 0}
        store.write_run_meta(run_id, meta)
        loaded = store.read_run_meta(run_id)
        assert loaded["run_id"] == run_id
        assert loaded["seed"] == 0

    def test_write_raw_blob(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        path = store.write_raw_blob(run_id, "harbor_stdout.txt", "hello\n")
        assert path.exists()
        assert path.read_text() == "hello\n"

    def test_raw_blob_in_raw_subdir(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        path = store.write_raw_blob(run_id, "blob.json", "{}")
        assert path.parent.name == "raw"

    def test_append_trace_row_and_read(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        store.append_trace_row(run_id, {"step": 0, "task_id": "t1"})
        store.append_trace_row(run_id, {"step": 1, "task_id": "t1"})
        rows = store.read_trace_rows(run_id)
        assert len(rows) == 2
        assert rows[0]["step"] == 0
        assert rows[1]["step"] == 1

    def test_read_trace_rows_empty(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        assert store.read_trace_rows(run_id) == []

    def test_new_run_id_unique(self, store: RunStore) -> None:
        ids = {store.new_run_id() for _ in range(20)}
        assert len(ids) == 20

    # C2.W3.T7: trace.jsonl touched at write_run_meta time
    def test_write_run_meta_creates_trace_jsonl(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        assert (store.run_dir(run_id) / "trace.jsonl").exists()

    # C2.W3.T7: basename enforcement in write_raw_blob
    def test_write_raw_blob_rejects_path_traversal(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        with pytest.raises(ValueError, match="plain filename"):
            store.write_raw_blob(run_id, "../evil.txt", "bad")

    def test_write_raw_blob_rejects_subpath(self, store: RunStore) -> None:
        run_id = store.new_run_id()
        store.write_run_meta(run_id, {"run_id": run_id})
        with pytest.raises(ValueError, match="plain filename"):
            store.write_raw_blob(run_id, "sub/dir/file.txt", "bad")
