"""Thin orchestrator: harbor_cli + store + normalize wired together."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from harness.harbor_cli import HarborRunner, harbor_exec
from harness.normalize import normalize_harbor_run
from harness.store import RunStore


def run_taskset(
    *,
    dataset_ref: str,
    agent_id: str,
    model_id: str,
    seed: int = 0,
    max_tasks: int = 0,
    concurrency: int = 1,
    store: RunStore,
    runner: HarborRunner | None = None,
    env: Mapping[str, str] | None = None,
    extra_argv: list[str] | None = None,
) -> dict[str, Any]:
    """Run a taskset via Harbor; persist raw + normalized output; return run metadata."""
    runner = runner or HarborRunner()
    run_id = store.new_run_id()

    argv = runner.build_harbor_argv(
        dataset_ref,
        agent=agent_id,
        model=model_id,
        seed=seed,
        max_tasks=max_tasks,
        concurrency=concurrency,
        extra=extra_argv or [],
    )
    meta: dict[str, Any] = {
        "run_id": run_id,
        "dataset_ref": dataset_ref,
        "agent_id": agent_id,
        "model_id": model_id,
        "seed": seed,
        "argv": argv,
    }
    store.write_run_meta(run_id, meta)

    rc, stdout, stderr = harbor_exec(argv, env=env)
    store.write_raw_blob(run_id, "harbor_stdout.txt", stdout)
    store.write_raw_blob(run_id, "harbor_stderr.txt", stderr)

    raw_events = _parse_harbor_stdout(stdout)
    store.write_raw_blob(run_id, "harbor_events.json", json.dumps(raw_events))

    rows = normalize_harbor_run(
        raw_events,
        task_id=dataset_ref,
        task_version="",
        agent_id=agent_id,
        model_id=model_id,
    )
    for row in rows:
        store.append_trace_row(run_id, row)

    meta["returncode"] = rc
    store.write_run_meta(run_id, meta)
    return meta


def _parse_harbor_stdout(stdout: str) -> list[dict[str, Any]]:
    """Extract JSON event objects from Harbor stdout (one JSON per line; skip noise)."""
    events: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                events.append(obj)
        except json.JSONDecodeError:
            continue
    return events


def _default_store(runs_root: Path | None = None) -> RunStore:
    root = runs_root or Path("runs")
    return RunStore(root)
