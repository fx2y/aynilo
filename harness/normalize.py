"""Harbor output -> normalized trace rows; pure functional; no subprocess."""

from __future__ import annotations

from typing import Any


def trace_row_from_event(
    event: dict[str, Any],
    *,
    step: int,
    agent_id: str,
    model_id: str,
    task_id: str = "",
    task_version: str = "",
) -> dict[str, Any]:
    """Map one Harbor event dict to a normalized trace row.

    Event fields task_id/task_version take priority over params (C2.W3.T6).
    Raises ValueError if task_id absent from both event and fallback param.
    Full event preserved under 'raw'; zero-drop behavior (C2.W3.T5).
    """
    ev_task_id = str(event.get("task_id") or task_id)
    ev_task_version = str(event.get("task_version") or task_version)
    if not ev_task_id:
        raise ValueError(f"step {step}: event missing 'task_id' and no fallback provided")
    return {
        "task_id": ev_task_id,
        "task_version": ev_task_version,
        "agent_id": agent_id,
        "model_id": model_id,
        "step": step,
        "tool": event.get("tool"),
        "out_ref": event.get("out_ref"),
        "reward": event.get("reward"),
        "judge": event.get("judge"),  # C3 additive: judge verdict payload
        # C4.K5: observable state — reward must not depend on hidden state.
        "obs": event.get("obs", {}),
        "done": bool(event.get("done", False)),
        "done_reason": event.get("done_reason", ""),
        "info": event.get("info", {}),
        "raw": event,  # C2.W3.T5: full event preserved; zero-drop
    }


def normalize_harbor_run(
    raw_events: list[dict[str, Any]],
    *,
    agent_id: str,
    model_id: str,
    task_id: str = "",
    task_version: str = "",
) -> list[dict[str, Any]]:
    """Convert raw Harbor event list to normalized trace rows (stable step indices).

    task_id/task_version are fallbacks; event fields take priority (C2.W3.T6).
    """
    return [
        trace_row_from_event(
            ev,
            step=i,
            agent_id=agent_id,
            model_id=model_id,
            task_id=task_id,
            task_version=task_version,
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
