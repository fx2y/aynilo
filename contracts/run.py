"""RunSpec v0.1: task selection, seed, budgets, provider, trace settings."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from contracts.base import Versioned
from contracts.ids import ensure_cid
from contracts.shared import BudgetSpec

_VALID_PROVIDERS = {"local", "modal"}
_VALID_TRACE_MODES = {"full", "compact", "none"}


class RunSpec(Versioned):
    run_id: str = ""
    task_ids: list[str] = Field(default_factory=list)
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)
    seed: int = Field(default=0, ge=0)
    provider: Literal["local", "modal"] = "local"
    budget: BudgetSpec = Field(default_factory=BudgetSpec)
    trace_mode: Literal["full", "compact", "none"] = "full"

    @model_validator(mode="after")
    def _compute_cid(self) -> RunSpec:
        data = self.model_dump(mode="json")
        object.__setattr__(self, "run_id", ensure_cid(data, "run_id", "schema_version"))
        return self
