"""Episode emitter: normalize_harbor_run rows → RolloutEpisode JSONL (C4.W3.T2, C7.W7.T1).

Reuses trace_row_from_event / attach_verdict from harness.normalize.
Append-only JSONL: each line is a RolloutEpisode JSON object.
episode_id = sha256[:16] of episode JSON (content-addressed).
Deterministic: same rows → same episode_id.
Episode-level counters aggregated at emission boundary (C5.W2.T1):
  tokens_in, tokens_out, latency_s, judge_calls — all default 0; source tag = "step_sum".
episode_to_trajectory: maps RolloutEpisode to verifiers format {prompt,completion,reward,metadata}.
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


def _aggregate_counters(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate per-step counters into episode-level totals.

    C5.W2.T1: tokens_in/out, latency_s, judge_calls — all default 0.
    source_tag="step_sum" signals these are aggregated (not directly observed).
    Reads from row["raw"] (full event preserved by normalize_harbor_run) for cost fields;
    falls back to row itself if raw absent.
    """
    tokens_in = 0.0
    tokens_out = 0.0
    latency_s = 0.0
    judge_calls = 0
    for row in rows:
        # Cost fields live in the original event (row["raw"]); normalized row omits them.
        src = row.get("raw") or row
        tokens_in += float(src.get("tokens_in") or 0.0)
        tokens_out += float(src.get("tokens_out") or 0.0)
        latency_s += float(src.get("latency_s") or 0.0)
        if row.get("judge") is not None:
            judge_calls += 1
    return {
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_s": latency_s,
        "judge_calls": judge_calls,
        "counter_source": "step_sum",
    }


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
        info={
            "cfg_sha": cfg_sha,
            "agent_id": agent_id,
            "model_id": model_id,
            **_aggregate_counters(rows),
        },
    )
    # Fill episode_id after full construction (CID pattern: object.__setattr__)
    ep_dict = episode.model_dump(mode="json")
    eid = _episode_id(ep_dict)
    object.__setattr__(episode, "episode_id", eid)
    return episode


def episode_to_jsonl_line(episode: RolloutEpisode) -> str:
    """Serialize one episode to a single JSONL line (canonical JSON)."""
    return json.dumps(episode.model_dump(mode="json"), sort_keys=True)


def episode_to_trajectory(episode: RolloutEpisode | dict[str, Any]) -> dict[str, Any]:
    """Map RolloutEpisode to verifiers trajectory record (C7.W7.T1).

    Field mapping (sentinel defaults explicit):
      prompt      <- first step obs.prompt or ex_id (str; never None)
      completion  <- concatenated step act serializations (str)
      reward      <- final_reward (float; 0.0 sentinel for unknown)
      metadata    <- {episode_id, ex_id, done_reason, step_count, info fields}

    Deterministic: same episode => same trajectory bytes (sorted keys).
    Roundtrip: trajectory metadata includes episode_id for reverse lookup.
    """
    if isinstance(episode, RolloutEpisode):
        ep: dict[str, Any] = episode.model_dump(mode="json")
    else:
        ep = dict(episode)

    steps: list[dict[str, Any]] = ep.get("steps") or []
    info: dict[str, Any] = ep.get("info") or {}

    # prompt: first step observation prompt or fallback to ex_id
    prompt = ""
    if steps:
        first_obs = steps[0].get("obs") or {}
        prompt = str(first_obs.get("prompt") or ep.get("ex_id") or "")
    if not prompt:
        prompt = str(ep.get("ex_id") or "")

    # completion: join step act payloads as canonical JSON lines
    completion_parts: list[str] = []
    for step in steps:
        act = step.get("act") or {}
        if act:
            completion_parts.append(json.dumps(act, sort_keys=True))
    completion = "\n".join(completion_parts)

    # reward: final_reward; 0.0 sentinel if absent
    reward = float(ep.get("final_reward") or 0.0)

    # metadata: stable provenance fields for RL consumer
    metadata: dict[str, Any] = {
        "episode_id": ep.get("episode_id", ""),
        "ex_id": ep.get("ex_id", ""),
        "done_reason": ep.get("done_reason"),
        "step_count": len(steps),
        "parent_episode_id": ep.get("parent_episode_id", ""),
    }
    # Propagate counters from info (tokens/latency/judge_calls)
    for key in ("tokens_in", "tokens_out", "latency_s", "judge_calls", "cfg_sha"):
        if key in info:
            metadata[key] = info[key]

    return {
        "prompt": prompt,
        "completion": completion,
        "reward": reward,
        "metadata": metadata,
    }


def attach_verdict_to_row(row: dict[str, Any], verdict: dict[str, Any]) -> dict[str, Any]:
    """Thin re-export of attach_verdict for callers who import from rollout_emit."""
    return attach_verdict(row, verdict)
