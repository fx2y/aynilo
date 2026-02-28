"""Asset cache: content-addressed blob store at ~/.cache/rlft/artifacts/<sha256>."""

from __future__ import annotations

import hashlib
import os
import shutil
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from contracts.shared import ArtifactRef, MountSpec, validate_artifact_name


def artifact_cache_dir() -> Path:
    """Return the root cache directory (XDG_CACHE_HOME aware)."""
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "rlft" / "artifacts"


def resolve_blob(ref: ArtifactRef) -> Path:
    """Return the local cache path for a blob ref; does NOT download."""
    return artifact_cache_dir() / ref.sha256


def plan_mounts(
    inputs: Sequence[ArtifactRef],
    mounts: Sequence[MountSpec] = (),
) -> list[MountSpec]:
    """Map cached input blobs + explicit mounts into validated MountSpec entries.

    Provider-neutral: callers decide how to apply these mounts.
    """
    planned = [
        MountSpec(src=str(_require_blob(ref)), dst=f"/mnt/artifacts/{ref.name}", read_only=True)
        for ref in inputs
    ]
    for mount in mounts:
        _require_existing_path(Path(mount.src), kind="mount source")
        planned.append(mount)
    return planned


def output_artifact_name(output_path: str) -> str:
    """Map a container output path to a safe local artifact name."""
    if "\\" in output_path:
        raise ValueError(f"output path must use POSIX separators: {output_path!r}")
    pure = PurePosixPath(output_path)
    if pure.name in {"", ".", ".."}:
        raise ValueError(f"output path must name a file, got: {output_path!r}")
    if any(part == ".." for part in pure.parts):
        raise ValueError(f"output path must not traverse directories: {output_path!r}")
    return validate_artifact_name(pure.name)


def stage_output_path(run_id: str, output_path: str, index: int) -> tuple[str, Path]:
    """Return a safe staging path for one copied-out artifact."""
    name = output_artifact_name(output_path)
    stage_dir = artifact_cache_dir() / ".staging" / hashlib.sha256(run_id.encode()).hexdigest()[:16]
    stage_dir.mkdir(parents=True, exist_ok=True)
    return name, stage_dir / f"{index:03d}-{name}"


def store_blob(src: Path, *, name: str) -> ArtifactRef:
    """Hash a local file into the content-addressed cache and return its ref."""
    _require_existing_path(src, kind="artifact output")
    cache = artifact_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    with src.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    sha256 = digest.hexdigest()
    cached = cache / sha256
    if not cached.exists():
        shutil.copyfile(src, cached)

    return ArtifactRef(
        name=validate_artifact_name(name), sha256=sha256, size_bytes=src.stat().st_size
    )


def _require_blob(ref: ArtifactRef) -> Path:
    blob = resolve_blob(ref)
    return _require_existing_path(blob, kind="artifact blob")


def _require_existing_path(path: Path, *, kind: str) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"{kind} missing: {path}")
    return path
