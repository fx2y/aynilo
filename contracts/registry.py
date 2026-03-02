"""Explicit contract registry: ordered list of top-level specs for schema gen."""

from __future__ import annotations

from contracts.dataset_registry import DatasetRegistry
from contracts.judge import JudgeSpec
from contracts.result import ResultSpec
from contracts.rollout import RolloutEpisode
from contracts.run import RunSpec
from contracts.task import TaskSpec
from contracts.task_check import TaskCheckReport
from contracts.taskset import TaskSetSpec
from contracts.trace import TraceSpec

# Explicit ordered list — schema gen iterates this, not filesystem discovery.
TOP_LEVEL_SCHEMAS: list[type] = [
    TaskSpec,
    RunSpec,
    TaskSetSpec,
    JudgeSpec,
    TraceSpec,
    ResultSpec,
    RolloutEpisode,
    TaskCheckReport,
    DatasetRegistry,
]

__all__ = ["TOP_LEVEL_SCHEMAS"]
