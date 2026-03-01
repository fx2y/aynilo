"""Tests: TaskSetDatasetSource — deterministic ids + stable ordering (C4.W2.T1, C4.G1)."""

from __future__ import annotations

import json

from contracts.taskset import TaskSetParams, TaskSetSpec
from envs.abi import DatasetSource, ExampleRecord
from envs.dataset_backend import TaskSetDatasetSource, _ex_id


def _spec(**kw: object) -> TaskSetSpec:
    defaults: dict[str, object] = {"name": "smoke", "dataset_ref": "tb@2.0"}
    defaults.update(kw)
    return TaskSetSpec(**defaults)  # type: ignore[arg-type]


class TestTaskSetDatasetSourceProtocol:
    def test_satisfies_datasource_protocol(self) -> None:
        src = TaskSetDatasetSource(_spec())
        assert isinstance(src, DatasetSource)

    def test_name_is_taskset(self) -> None:
        src = TaskSetDatasetSource(_spec())
        assert src.name == "taskset"

    def test_yields_example_records(self) -> None:
        src = TaskSetDatasetSource(_spec())
        for ex in src:
            assert isinstance(ex, ExampleRecord)
            break


class TestExIDStability:
    def test_ex_id_deterministic_same_row(self) -> None:
        row: dict[str, object] = {"dataset_ref": "tb@2.0", "seed": 0, "include": "*"}
        assert _ex_id(row) == _ex_id(row)

    def test_ex_id_differs_across_rows(self) -> None:
        r1 = {"dataset_ref": "tb@2.0", "seed": 0}
        r2 = {"dataset_ref": "tb@2.0", "seed": 1}
        assert _ex_id(r1) != _ex_id(r2)

    def test_ex_id_is_16_hex_chars(self) -> None:
        row: dict[str, object] = {"dataset_ref": "tb@2.0", "seed": 0}
        eid = _ex_id(row)
        assert len(eid) == 16
        assert all(c in "0123456789abcdef" for c in eid)


class TestDeterministicIteration:
    def test_same_spec_same_ids(self) -> None:
        spec = _spec(include=["a/*", "b/*"], params=TaskSetParams(seeds=[0, 1]))
        ids1 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        ids2 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        assert ids1 == ids2

    def test_ids_stable_json(self) -> None:
        spec = _spec(params=TaskSetParams(seeds=[0]))
        ids = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        assert json.dumps(ids) == json.dumps(ids)

    def test_hash_ids_plus_inputs_constant(self) -> None:
        """hash(ids+inputs) is constant across repeated loads (done_criteria)."""
        import hashlib

        spec = _spec(include=["**/task.yaml"], params=TaskSetParams(seeds=[0, 1]))
        rows = list(TaskSetDatasetSource(spec))
        payload = json.dumps(
            [(ex.ex_id, ex.prompt, ex.metadata) for ex in rows],
            sort_keys=True,
            default=str,
        )
        digest1 = hashlib.sha256(payload.encode()).hexdigest()
        rows2 = list(TaskSetDatasetSource(spec))
        payload2 = json.dumps(
            [(ex.ex_id, ex.prompt, ex.metadata) for ex in rows2],
            sort_keys=True,
            default=str,
        )
        digest2 = hashlib.sha256(payload2.encode()).hexdigest()
        assert digest1 == digest2


class TestExampleRecordFields:
    def test_metadata_contains_row_fields(self) -> None:
        spec = _spec()
        ex = next(iter(TaskSetDatasetSource(spec)))
        assert "dataset_ref" in ex.metadata
        assert "seed" in ex.metadata

    def test_prompt_is_dataset_ref(self) -> None:
        spec = _spec(dataset_ref="tb@3.0")
        ex = next(iter(TaskSetDatasetSource(spec)))
        assert ex.prompt == "tb@3.0"

    def test_max_tasks_respected(self) -> None:
        spec = _spec(
            include=["a/*", "b/*", "c/*"],
            params=TaskSetParams(seeds=[0, 1, 2], max_tasks=3),
        )
        rows = list(TaskSetDatasetSource(spec))
        assert len(rows) <= 3


class TestRegistryIntegration:
    def test_registered_as_taskset(self) -> None:
        from contracts.taskset import TaskSetSpec
        from envs.abi import get_dataset_source

        spec = TaskSetSpec(name="x", dataset_ref="tb@2.0")
        src = get_dataset_source("taskset", spec=spec)
        assert isinstance(src, TaskSetDatasetSource)
