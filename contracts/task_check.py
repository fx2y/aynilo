"""TaskCheckReport: typed contract for `task check` pipeline output (C7.W2.T5).

Additive: new stage fields must have defaults. Exported to schemas/TaskCheckReport.json.
Stage keys are open (dict) to allow per-stage extension without schema churn.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from contracts.base import Model

# Deterministic exit code mapping (mirrors tools/task_check.py constants).
EXIT_PASS = 0
EXIT_LINT = 1
EXIT_FLAKE = 2
EXIT_RESOURCE = 3
EXIT_METADATA = 4
EXIT_ANTICHEAT = 5


class TaskCheckReport(Model):
    """Structured output of `task check` quality pipeline.

    `stages` maps stage name → stage result dict; open schema per stage.
    `exit_code` is the deterministic failure-stage code (0 = pass).
    """

    root: str
    passed: bool
    exit_code: int = Field(ge=0, le=5)
    stages: dict[str, Any] = Field(default_factory=dict)
