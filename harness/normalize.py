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
        "judge": event.get("judge"),  # C3 additive: judge verdict payload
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


def attach_verdict(
    row: dict[str, Any],
    verdict: dict[str, Any],
) -> dict[str, Any]:
    """Return a new trace row with the judge verdict attached.

    Pure: does not mutate the input row; preserves all existing fields.
    RunStatus semantics untouched — verdict is a separate payload.
    """
    return {**row, "judge": verdict}


def normalize_verdict(verdict_dump: dict[str, Any]) -> dict[str, Any]:
    """Normalize a JudgeVerdict.model_dump() to a stable row-storable shape.

    Strips None values for compactness; caller controls what is stored.
    """
    return {k: v for k, v in verdict_dump.items() if v is not None}
