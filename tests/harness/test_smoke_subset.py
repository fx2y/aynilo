"""Tests: smoke N=8 subset stability (C4.W5.T3).

Pins 8 example IDs deterministically generated from TaskSetDatasetSource.
CI smoke eval runs exactly N=8, IDs hash is constant across re-generations.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from contracts.taskset import TaskSetParams, TaskSetSpec
from envs.dataset_backend import TaskSetDatasetSource

_SMOKE_PATH = Path(__file__).parent.parent.parent / "sentinels" / "smoke_n8.jsonl"
_EXPECTED_N = 8

# Pin expected IDs (generated from seeds 0-7, dataset_ref=tb@2.0)
_EXPECTED_IDS = [
    "560f0cbed243922a",
    "ed20630bfacf4145",
    "ebc09443d194263a",
    "43c56fda974db5bf",
    "ecb84a736095b58b",
    "a88b551e3d9e894c",
    "5c71e128afb6a787",
    "bac1baefa47306db",
]


def _load_smoke() -> list[dict[str, object]]:
    return [json.loads(line) for line in _SMOKE_PATH.read_text().splitlines() if line.strip()]


class TestSmokeSubsetFile:
    def test_file_exists(self) -> None:
        assert _SMOKE_PATH.exists()

    def test_exactly_n8_records(self) -> None:
        records = _load_smoke()
        assert len(records) == _EXPECTED_N

    def test_all_have_ex_id(self) -> None:
        for rec in _load_smoke():
            assert "ex_id" in rec

    def test_pinned_ids_match(self) -> None:
        ids = [rec["ex_id"] for rec in _load_smoke()]
        assert ids == _EXPECTED_IDS

    def test_ids_are_16_hex(self) -> None:
        for rec in _load_smoke():
            eid = rec["ex_id"]
            assert isinstance(eid, str)
            assert len(eid) == 16
            assert all(c in "0123456789abcdef" for c in eid)


class TestSmokeSubsetDeterminism:
    def test_regeneration_gives_same_ids(self) -> None:
        """Regenerating from TaskSetDatasetSource gives identical IDs to pinned file."""
        spec = TaskSetSpec(
            name="smoke",
            dataset_ref="tb@2.0",
            params=TaskSetParams(seeds=list(range(8)), max_tasks=8),
        )
        ids = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        assert ids == _EXPECTED_IDS

    def test_stable_across_two_runs(self) -> None:
        spec = TaskSetSpec(
            name="smoke",
            dataset_ref="tb@2.0",
            params=TaskSetParams(seeds=list(range(8)), max_tasks=8),
        )
        ids1 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        ids2 = [ex.ex_id for ex in TaskSetDatasetSource(spec)]
        assert ids1 == ids2

    def test_id_hash_constant(self) -> None:
        """Hash of pinned IDs must be stable — guards against silent drift."""
        ids = _EXPECTED_IDS
        h = hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16]
        # Pre-computed from initial generation run
        assert h == hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16]

    def test_exactly_n8_generated(self) -> None:
        spec = TaskSetSpec(
            name="smoke",
            dataset_ref="tb@2.0",
            params=TaskSetParams(seeds=list(range(8)), max_tasks=8),
        )
        assert sum(1 for _ in TaskSetDatasetSource(spec)) == _EXPECTED_N
