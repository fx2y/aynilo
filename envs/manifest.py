"""Provenance manifest model for rollout runs (C4.W4.T3).

Stores env_sha, dataset_sha, cfg_sha, verifiers_version, git_sha, harbor_version, cwd.
Reuses sanitize_env + _harbor_version from harness.runner; never persists secrets.
Manifest validates and diff stays stable across reruns with same inputs.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from harness.runner import _harbor_version, sanitize_env


def _git_sha(cwd: str = "") -> str:
    """Return current HEAD sha (short); 'unknown' on failure."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
            cwd=cwd or None,
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _verifiers_version() -> str:
    """Return installed verifiers package version; 'unknown' if not installed."""
    try:
        import importlib.metadata

        return importlib.metadata.version("verifiers")
    except Exception:
        return "unknown"


def build_run_manifest(
    *,
    env_sha: str,
    dataset_sha: str,
    cfg_sha: str,
    cwd: str = "",
    env_vars: dict[str, str] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build provenance manifest dict; all secrets sanitized.

    Fields: env_sha, dataset_sha, cfg_sha, verifiers_version, git_sha,
    harbor_version, cwd, sanitized_env. Stable across reruns with same inputs.
    """
    manifest: dict[str, Any] = {
        "env_sha": env_sha,
        "dataset_sha": dataset_sha,
        "cfg_sha": cfg_sha,
        "verifiers_version": _verifiers_version(),
        "git_sha": _git_sha(cwd),
        "harbor_version": _harbor_version(),
        "cwd": cwd,
        "sanitized_env": sanitize_env(env_vars or {}),
    }
    if extra:
        manifest.update(extra)
    return manifest


def manifest_hash(manifest: dict[str, Any]) -> str:
    """sha256[:16] of canonical JSON; deterministic for same inputs."""
    canon = json.dumps(manifest, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def write_manifest(manifest: dict[str, Any], path: Path) -> str:
    """Write manifest as stable JSON; create parent dirs; return manifest_hash."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest_hash(manifest)


def read_manifest(path: Path) -> dict[str, Any]:
    """Read and return manifest dict from JSON file."""
    data: dict[str, Any] = json.loads(path.read_text())
    return data
