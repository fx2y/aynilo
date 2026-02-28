"""Replay helpers: resolve a run_id into exact task/agent refs for deterministic re-runs."""

from __future__ import annotations

from typing import Any

from harness.store import RunStore


def load_run(run_id: str, store: RunStore) -> dict[str, Any]:
    """Load run metadata by run_id."""
    return store.read_run_meta(run_id)


def resolve_replay(run_id: str, store: RunStore) -> dict[str, Any]:
    """Return the exact refs needed to replay a run: dataset, agent, model, seed, argv."""
    meta = store.read_run_meta(run_id)
    return {
        "run_id": run_id,
        "dataset_ref": meta.get("dataset_ref"),
        "agent_id": meta.get("agent_id"),
        "model_id": meta.get("model_id"),
        "seed": meta.get("seed"),
        "argv": meta.get("argv"),
    }
