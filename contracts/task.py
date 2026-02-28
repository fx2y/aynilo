"""TaskSpec v0.1: identity, image ref, cmd, env, mounts, resources, timeout, artifacts."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

from pydantic import Field, field_validator, model_validator

from contracts.base import Versioned
from contracts.ids import ensure_cid
from contracts.shared import ArtifactRef, MountSpec, ResourceSpec

_DIGEST_RE = re.compile(r"@sha256:[a-f0-9]{64}$")


def validate_image_ref(image: str) -> None:
    """Raise ValueError if image is not digest-pinned."""
    if not _DIGEST_RE.search(image):
        raise ValueError(f"image must be digest-pinned (name@sha256:<hex>), got: {image!r}")


def validate_output_path(path: str) -> str:
    """Allow file-like container paths, but reject traversal and empty tails."""
    if not path:
        raise ValueError("output path must be non-empty")
    if "\\" in path:
        raise ValueError(f"output path must use POSIX separators: {path!r}")
    pure = PurePosixPath(path)
    if pure.name in {"", ".", ".."}:
        raise ValueError(f"output path must name a file, got: {path!r}")
    if any(part == ".." for part in pure.parts):
        raise ValueError(f"output path must not traverse directories: {path!r}")
    return path


class TaskSpec(Versioned):
    task_id: str = ""
    name: str
    version: str
    image: str  # OCI ref pinned by digest
    cmd: list[str]
    env: dict[str, str] = Field(default_factory=dict)
    mounts: list[MountSpec] = Field(default_factory=list)
    resources: ResourceSpec = Field(default_factory=ResourceSpec)
    inputs: list[ArtifactRef] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    timeout_s: int = 900

    @field_validator("outputs")
    @classmethod
    def _validate_outputs(cls, outputs: list[str]) -> list[str]:
        for output in outputs:
            validate_output_path(output)
        return outputs

    @model_validator(mode="before")
    @classmethod
    def _validate_image(cls, data: Any) -> Any:
        if isinstance(data, dict):
            validate_image_ref(str(data.get("image", "")))
        return data

    @model_validator(mode="after")
    def _compute_cid(self) -> TaskSpec:
        data = self.model_dump(mode="json")
        object.__setattr__(self, "task_id", ensure_cid(data, "task_id", "schema_version"))
        return self
