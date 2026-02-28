"""Asset cache: content-addressed blob store at ~/.cache/rlft/artifacts/<sha256>."""

from __future__ import annotations

import os
from pathlib import Path

from contracts.shared import ArtifactRef, MountSpec


def artifact_cache_dir() -> Path:
    """Return the root cache directory (XDG_CACHE_HOME aware)."""
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "rlft" / "artifacts"


def resolve_blob(ref: ArtifactRef) -> Path:
    """Return the local cache path for a blob ref; does NOT download."""
    return artifact_cache_dir() / ref.sha256


def plan_mounts(inputs: list[ArtifactRef]) -> list[MountSpec]:
    """Map ArtifactRef list to read-only MountSpec entries.

    Provider-neutral: callers decide how to apply these mounts.
    """
    cache = artifact_cache_dir()
    return [
        MountSpec(
            src=str(cache / ref.sha256),
            dst=f"/mnt/artifacts/{ref.name}",
            read_only=True,
        )
        for ref in inputs
    ]
