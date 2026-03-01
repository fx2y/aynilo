"""Asset/provenance mapper for example metadata (C4.W2.T2).

Extracts image_refs, task_refs, cwd, harbor_version, sanitized_env from run meta.
Computes provenance_hash (sha256[:16]) for content-addressed tracing.
Reuses sanitize_env from harness.runner; never leaks secrets.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from harness.runner import sanitize_env


def _provenance_hash(data: dict[str, Any]) -> str:
    """sha256[:16] of canonical JSON of provenance fields."""
    canon = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def build_provenance(run_meta: dict[str, Any]) -> dict[str, Any]:
    """Extract provenance + assets from run_meta; return typed provenance dict.

    Args:
        run_meta: Run metadata dict from harness.runner.run_taskset or RunStore.

    Returns dict with: cwd, harbor_version, sanitized_env, image_refs, task_refs,
    provenance_hash. All secrets already stripped by sanitize_env at runner level;
    this layer only re-sanitizes inline env dicts passed ad-hoc.
    """
    cwd: str = run_meta.get("cwd", "")
    harbor_version: str = run_meta.get("harbor_version", "unknown")
    # sanitized_env may already be sanitized (from runner); re-sanitize for safety
    raw_env: dict[str, str] = run_meta.get("sanitized_env", {})
    safe_env = sanitize_env(raw_env) if raw_env else {}
    image_refs: list[str] = list(run_meta.get("image_refs") or [])
    task_refs: list[str] = list(run_meta.get("task_refs") or [])

    core: dict[str, Any] = {
        "cwd": cwd,
        "harbor_version": harbor_version,
        "image_refs": image_refs,
        "task_refs": task_refs,
    }
    p_hash = _provenance_hash(core)

    return {
        "cwd": cwd,
        "harbor_version": harbor_version,
        "sanitized_env": safe_env,
        "image_refs": image_refs,
        "task_refs": task_refs,
        "provenance_hash": p_hash,
    }


def attach_provenance(example: dict[str, Any], run_meta: dict[str, Any]) -> dict[str, Any]:
    """Return new example dict with provenance fields merged in (non-destructive)."""
    prov = build_provenance(run_meta)
    return {**example, "provenance": prov}
