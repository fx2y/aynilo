"""Tests: deterministic TaskSet expansion."""

from __future__ import annotations

import json

from contracts.taskset import TaskSetParams, TaskSetSpec
from harness.expand import expand_taskset, stable_sort_key


def _spec(**kw: object) -> TaskSetSpec:
    defaults: dict[str, object] = dict(name="smoke", dataset_ref="tb@2.0")
    defaults.update(kw)
    return TaskSetSpec(**defaults)  # type: ignore[arg-type]


class TestExpandDeterminism:
    def test_same_spec_same_output(self) -> None:
        spec = _spec(include=["**/task.yaml"], params=TaskSetParams(seeds=[0, 1]))
        assert expand_taskset(spec) == expand_taskset(spec)

    def test_json_bytes_stable(self) -> None:
        spec = _spec(include=["**/task.yaml"], params=TaskSetParams(seeds=[0]))
        rows = expand_taskset(spec)
        b1 = json.dumps(rows, indent=2, sort_keys=True)
        b2 = json.dumps(rows, indent=2, sort_keys=True)
        assert b1 == b2


class TestExpandSort:
    def test_sort_key_explicit(self) -> None:
        spec = _spec(include=["b/*", "a/*"], params=TaskSetParams(seeds=[1, 0]))
        rows = expand_taskset(spec)
        keys = [stable_sort_key(r) for r in rows]
        assert keys == sorted(keys)

    def test_seeds_all_present(self) -> None:
        spec = _spec(params=TaskSetParams(seeds=[3, 7]))
        rows = expand_taskset(spec)
        assert {r["seed"] for r in rows} == {3, 7}


class TestExpandMaxTasks:
    def test_max_tasks_caps_rows(self) -> None:
        spec = _spec(
            include=["a/*", "b/*", "c/*"],
            params=TaskSetParams(seeds=[0, 1, 2], max_tasks=4),
        )
        rows = expand_taskset(spec)
        assert len(rows) <= 4


class TestExpandFields:
    def test_row_has_required_fields(self) -> None:
        spec = _spec()
        rows = expand_taskset(spec)
        assert rows, "expected at least one row"
        row = rows[0]
        assert "taskset_id" in row
        assert "dataset_ref" in row
        assert "include" in row
        assert "exclude" in row
        assert "seed" in row

    def test_taskset_id_matches_spec(self) -> None:
        spec = _spec(include=["**/task.yaml"])
        rows = expand_taskset(spec)
        assert all(r["taskset_id"] == spec.taskset_id for r in rows)
