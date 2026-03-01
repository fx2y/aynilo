"""TaskSet → deterministic ExampleRecord iterator (C4.W2.T1).

Reuses expand_taskset + stable_sort_key from harness.expand.
Never randomizes; sampling belongs in trainer/orchestrator.
Registered as DatasetSource("taskset") so load_environment can resolve it by name.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from typing import cast

from contracts.taskset import TaskSetSpec
from envs.abi import DatasetSource, ExampleRecord, register_dataset_source
from harness.expand import expand_taskset


def _ex_id(row: dict[str, object]) -> str:
    """Stable ex_id from row content: sha256[:16] of canonical row JSON."""
    canon = json.dumps(row, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


class TaskSetDatasetSource:
    """DatasetSource backed by a TaskSetSpec expansion.

    Yields ExampleRecord in stable_sort_key order; deterministic across restarts.
    """

    name: str = "taskset"

    def __init__(self, spec: TaskSetSpec) -> None:
        # Expand once at construction; rows are frozen for lifetime of source.
        self._rows: list[dict[str, object]] = expand_taskset(spec)

    def __iter__(self) -> Iterator[ExampleRecord]:
        for row in self._rows:
            yield ExampleRecord(
                ex_id=_ex_id(row),
                prompt=str(row.get("dataset_ref", "")),
                metadata={str(k): v for k, v in row.items()},
            )


register_dataset_source("taskset", cast("type[DatasetSource]", TaskSetDatasetSource))
