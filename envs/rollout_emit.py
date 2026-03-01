"""Episode emitter: normalize_harbor_run rows → RolloutEpisode JSONL (C4.W3.T2).

Reuses trace_row_from_event / attach_verdict from harness.normalize.
Append-only JSONL: each line is a RolloutEpisode JSON object.
episode_id = sha256[:16] of episode JSON (content-addressed).
Deterministic: same rows → same episode_id.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from contracts.rollout import DoneReason, RolloutEpisode, RolloutStep
from harness.normalize import attach_verdict, normalize_harbor_run


def _episode_id(episode_dict: dict[str, Any]) -> str:
    """sha256[:16] of canonical episode JSON (excludes episode_id itself)."""
    body = {k: v for k, v in episode_dict.items() if k != "episode_id"}
    canon = json.dumps(body, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def rows_to_steps(rows: list[dict[str, Any]]) -> list[RolloutStep]:
    """Map normalized trace rows to RolloutStep list; step index = row order."""
    steps: list[RolloutStep] = []
    for row in rows:
        reward = float(row.get("reward") or 0.0)
        judge = row.get("judge")
        info: dict[str, Any] = {"tool": row.get("tool"), "out_ref": row.get("out_ref")}
        if judge is not None:
            info["judge"] = judge
        steps.append(
            RolloutStep(
                t=int(row["step"]),
                act={"tool": row.get("tool"), "out_ref": row.get("out_ref")},
                reward=reward,
                done=False,
                info=info,
            )
        )
    # Mark final step done
    if steps:
        last = steps[-1]
        object.__setattr__(last, "done", True)
    return steps


def _infer_done_reason(rows: list[dict[str, Any]]) -> DoneReason | None:
    """Infer done_reason from last row's raw event."""
    if not rows:
        return None
    raw = rows[-1].get("raw") or {}
    reason = raw.get("done_reason") or raw.get("finish_reason")
    _valid: set[DoneReason] = {"max_turns", "max_tokens", "timeout", "error", "ok"}
    if reason in _valid:
        dr: DoneReason = reason
        return dr
    return "ok"


def emit_episode(
    raw_events: list[dict[str, Any]],
    *,
    ex_id: str,
    agent_id: str,
    model_id: str,
    task_id: str = "",
    task_version: str = "",
    cfg_sha: str = "",
    parent_episode_id: str = "",
) -> RolloutEpisode:
    """Convert raw Harbor events into a content-addressed RolloutEpisode.

    Deterministic: identical inputs → identical episode_id.
    Reuses normalize_harbor_run for row normalization (zero-drop).
    """
    rows = normalize_harbor_run(
        raw_events,
        agent_id=agent_id,
        model_id=model_id,
        task_id=task_id,
        task_version=task_version,
    )
    steps = rows_to_steps(rows)
    final_reward = steps[-1].reward if steps else 0.0
    done_reason = _infer_done_reason(rows)
    episode = RolloutEpisode(
        ex_id=ex_id,
        parent_episode_id=parent_episode_id,
        steps=steps,
        final_reward=final_reward,
        done_reason=done_reason,
        info={"cfg_sha": cfg_sha, "agent_id": agent_id, "model_id": model_id},
    )
    # Fill episode_id after full construction (CID pattern: object.__setattr__)
    ep_dict = episode.model_dump(mode="json")
    eid = _episode_id(ep_dict)
    object.__setattr__(episode, "episode_id", eid)
    return episode


def episode_to_jsonl_line(episode: RolloutEpisode) -> str:
    """Serialize one episode to a single JSONL line (canonical JSON)."""
    return json.dumps(episode.model_dump(mode="json"), sort_keys=True)


def attach_verdict_to_row(row: dict[str, Any], verdict: dict[str, Any]) -> dict[str, Any]:
    """Thin re-export of attach_verdict for callers who import from rollout_emit."""
    return attach_verdict(row, verdict)
