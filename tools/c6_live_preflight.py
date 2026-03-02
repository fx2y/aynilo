#!/usr/bin/env python3
"""Fail-closed preflight for C6 live no-mock sign-off."""

from __future__ import annotations

import gzip
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Final

TIMEOUT_S: Final[float] = 15.0
REQUIRED_ENV: Final[tuple[str, ...]] = (
    "C6_LIVE_RUNS_API",
    "C6_LIVE_RUNS_API_TOKEN",
    "C6_LIVE_RUN_ID",
    "C6_LIVE_TRACE_ID",
    "C6_LIVE_BASE_RUN_ID",
    "C6_LIVE_CAND_RUN_ID",
)


@dataclass(frozen=True)
class LiveEnv:
    runs_api: str
    runs_api_token: str
    run_id: str
    trace_id: str
    base_run_id: str
    cand_run_id: str


def _require_env() -> LiveEnv:
    missing = [name for name in REQUIRED_ENV if not os.getenv(name)]
    if missing:
        raise ValueError(f"missing required env: {', '.join(missing)}")
    return LiveEnv(
        runs_api=str(os.environ["C6_LIVE_RUNS_API"]).rstrip("/"),
        runs_api_token=str(os.environ["C6_LIVE_RUNS_API_TOKEN"]),
        run_id=str(os.environ["C6_LIVE_RUN_ID"]),
        trace_id=str(os.environ["C6_LIVE_TRACE_ID"]),
        base_run_id=str(os.environ["C6_LIVE_BASE_RUN_ID"]),
        cand_run_id=str(os.environ["C6_LIVE_CAND_RUN_ID"]),
    )


def _fetch_json(env: LiveEnv, path: str) -> object:
    url = f"{env.runs_api}{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {env.runs_api_token}",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} for {path}: {body[:200]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"network error for {path}: {exc.reason}") from exc

    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON for {path}: {exc}") from exc


def _expect_dict(payload: object, path: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise RuntimeError(f"{path}: expected object, got {type(payload).__name__}")
    out: dict[str, object] = {}
    for key, value in payload.items():
        if isinstance(key, str):
            out[key] = value
    return out


def _expect_list(value: object, path: str) -> list[object]:
    if not isinstance(value, list):
        raise RuntimeError(f"{path}: expected list")
    return value


def _check_runs_list(env: LiveEnv) -> None:
    payload = _expect_dict(_fetch_json(env, "/runs?limit=1&sort=desc"), "/runs")
    _expect_list(payload.get("items"), "/runs.items")
    if "next_cursor" not in payload:
        raise RuntimeError("/runs: missing next_cursor")
    print("OK  /runs?limit=1&sort=desc")


def _check_run_detail(env: LiveEnv) -> None:
    path = f"/runs/{urllib.parse.quote(env.run_id, safe='')}"
    payload = _expect_dict(_fetch_json(env, path), path)
    if payload.get("run_id") != env.run_id:
        raise RuntimeError(f"{path}: run_id mismatch")
    _expect_list(payload.get("steps"), f"{path}.steps")
    if not payload.get("trace_id"):
        raise RuntimeError(f"{path}: missing trace_id")
    print(f"OK  {path}")


def _check_trace_detail(env: LiveEnv) -> None:
    path = f"/traces/{urllib.parse.quote(env.trace_id, safe='')}"
    payload = _expect_dict(_fetch_json(env, path), path)
    if payload.get("trace_id") != env.trace_id:
        raise RuntimeError(f"{path}: trace_id mismatch")
    _expect_list(payload.get("steps"), f"{path}.steps")
    if not payload.get("run_id"):
        raise RuntimeError(f"{path}: missing run_id")
    print(f"OK  {path}")


def _check_compare(env: LiveEnv) -> None:
    qs = urllib.parse.urlencode(
        {
            "base": env.base_run_id,
            "cand": env.cand_run_id,
            "changed_only": "true",
        }
    )
    path = f"/compare?{qs}"
    payload = _expect_dict(_fetch_json(env, path), path)
    if "base_run_id" not in payload or "cand_run_id" not in payload:
        raise RuntimeError(f"{path}: missing run ids")
    if "delta_score" not in payload:
        raise RuntimeError(f"{path}: missing delta_score")
    _expect_list(payload.get("tasks"), f"{path}.tasks")
    print(f"OK  {path}")


def _check_leaderboard(env: LiveEnv) -> None:
    path = "/leaderboard?limit=5&sort_by=score"
    payload = _expect_dict(_fetch_json(env, path), path)
    _expect_list(payload.get("items"), f"{path}.items")
    print(f"OK  {path}")


def main() -> int:
    try:
        env = _require_env()
        _check_runs_list(env)
        _check_run_detail(env)
        _check_trace_detail(env)
        _check_compare(env)
        _check_leaderboard(env)
    except (ValueError, RuntimeError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1

    print("PASS c6 live preflight")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
