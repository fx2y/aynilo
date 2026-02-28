"""Local engine detection: docker first, podman fallback; memoized."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Engine:
    """Detected local container engine."""

    binary: str  # e.g. "docker" or "podman"

    @property
    def name(self) -> str:
        return self.binary


@lru_cache(maxsize=1)
def detect_engine() -> Engine:
    """Return docker or podman Engine; raise RuntimeError if neither found.

    Memoized: detection runs once per process.
    """
    for candidate in ("docker", "podman"):
        if shutil.which(candidate):
            return Engine(binary=candidate)
    raise RuntimeError(
        "No container engine found. Install docker or podman and ensure it's on PATH."
    )
