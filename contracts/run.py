"""RunSpec v0.1: task selection, seed, budgets, provider, trace settings."""

from __future__ import annotations

from pydantic import Field, model_validator

from contracts.base import Versioned
from contracts.ids import cid_body
from contracts.shared import BudgetSpec


class RunSpec(Versioned):
    run_id: str = ""
    task_ids: list[str] = Field(default_factory=list)
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)
    seed: int = 0
    provider: str = "local"  # "local" | "modal"
    budget: BudgetSpec = Field(default_factory=BudgetSpec)
    trace_mode: str = "full"  # "full" | "compact" | "none"

    @model_validator(mode="after")
    def _compute_cid(self) -> RunSpec:
        if self.run_id:
            return self
        data = self.model_dump(mode="json")
        new_id = cid_body(data, "run_id", "schema_version")
        object.__setattr__(self, "run_id", new_id)
        return self
