"""Deterministic TaskSet expansion: same spec -> byte-stable ordered rows."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from contracts.taskset import TaskSetSpec
from harness.taskset import load_taskset


def stable_sort_key(row: dict[str, Any]) -> tuple[str, int, str]:
    """Explicit sort order: (dataset_ref, seed, include). All keys declared."""
    return (row["dataset_ref"], row["seed"], row.get("include", ""))


def expand_taskset(spec: TaskSetSpec) -> list[dict[str, Any]]:
    """Expand spec into deterministically sorted run rows (dataset x seeds x includes)."""
    includes = spec.include if spec.include else ["*"]
    rows: list[dict[str, Any]] = [
        {
            "taskset_id": spec.taskset_id,
            "dataset_ref": spec.dataset_ref,
            "include": pattern,
            "exclude": list(spec.exclude),
            "seed": seed,
        }
        for seed in spec.params.seeds
        for pattern in includes
    ]
    rows = sorted(rows, key=stable_sort_key)
    if spec.params.max_tasks > 0:
        rows = rows[: spec.params.max_tasks]
    return rows


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: python -m harness.expand <taskset.yaml>", file=sys.stderr)
        sys.exit(1)
    spec = load_taskset(Path(sys.argv[1]))
    rows = expand_taskset(spec)
    print(json.dumps(rows, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
