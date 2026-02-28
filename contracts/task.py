"""TaskSpec v0.1: identity, image ref, cmd, env, mounts, resources, timeout, artifacts."""

from __future__ import annotations

import re
from typing import Any

from pydantic import Field, model_validator

from contracts.base import Versioned
from contracts.ids import cid_body
from contracts.shared import ArtifactRef, MountSpec, ResourceSpec

_DIGEST_RE = re.compile(r"@sha256:[a-f0-9]{64}$")


def validate_image_ref(image: str) -> None:
    """Raise ValueError if image is not digest-pinned."""
    if not _DIGEST_RE.search(image):
        raise ValueError(f"image must be digest-pinned (name@sha256:<hex>), got: {image!r}")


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

    @model_validator(mode="before")
    @classmethod
    def _validate_image(cls, data: Any) -> Any:
        if isinstance(data, dict):
            validate_image_ref(str(data.get("image", "")))
        return data

    @model_validator(mode="after")
    def _compute_cid(self) -> TaskSpec:
        if self.task_id:
            return self
        data = self.model_dump(mode="json")
        new_id = cid_body(data, "task_id", "schema_version")
        object.__setattr__(self, "task_id", new_id)
        return self
