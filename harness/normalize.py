"""Harbor output -> normalized trace rows; pure functional; no subprocess."""

from __future__ import annotations

from typing import Any


def trace_row_from_event(
    event: dict[str, Any],
    *,
    step: int,
    task_id: str,
    task_version: str,
    agent_id: str,
    model_id: str,
) -> dict[str, Any]:
    """Map one Harbor event dict to a normalized trace row.

    Required fields always present; raw event fields preserved under 'raw'.
    """
    return {
        "task_id": task_id,
        "task_version": task_version,
        "agent_id": agent_id,
        "model_id": model_id,
        "step": step,
        "tool": event.get("tool"),
        "out_ref": event.get("out_ref"),
        "reward": event.get("reward"),
    }


def normalize_harbor_run(
    raw_events: list[dict[str, Any]],
    *,
    task_id: str,
    task_version: str,
    agent_id: str,
    model_id: str,
) -> list[dict[str, Any]]:
    """Convert raw Harbor event list to normalized trace rows (stable step indices)."""
    return [
        trace_row_from_event(
            ev,
            step=i,
            task_id=task_id,
            task_version=task_version,
            agent_id=agent_id,
            model_id=model_id,
        )
        for i, ev in enumerate(raw_events)
    ]
