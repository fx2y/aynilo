"""TaskSetSpec v0.1: dataset selection, expansion params, budgets."""

from __future__ import annotations

from pydantic import Field, model_validator

from contracts.base import Model, Versioned
from contracts.ids import ensure_cid
from contracts.shared import BudgetSpec


class TaskSetParams(Model):
    """Expansion matrix: seeds, task cap, parallelism."""

    seeds: list[int] = Field(default_factory=lambda: [0], min_length=1)
    max_tasks: int = Field(default=0, ge=0, description="0 = unlimited")
    concurrency: int = Field(default=1, ge=1, description="Parallel tasks; min 1")


class TaskSetSpec(Versioned):
    taskset_id: str = ""
    name: str
    dataset_ref: str
    include: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    params: TaskSetParams = Field(default_factory=TaskSetParams)
    budgets: BudgetSpec = Field(default_factory=BudgetSpec)

    @model_validator(mode="after")
    def _compute_cid(self) -> TaskSetSpec:
        data = self.model_dump(mode="json")
        object.__setattr__(self, "taskset_id", ensure_cid(data, "taskset_id", "schema_version"))
        return self
