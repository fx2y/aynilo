"""Terminal-Bench task directory anatomy: required file constants + manifest/policy models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import model_validator

from contracts.base import Model
from contracts.judge import JudgeMode

REQUIRED: frozenset[str] = frozenset({"Dockerfile", "docker-compose.yaml", "task.yaml", "tests"})
OPTIONAL: frozenset[str] = frozenset({"run-tests.sh", "solution.sh"})


class TaskJudgePolicy(Model):
    """Task-local judge policy parsed from task.yaml judge: block.

    LLM type requires non-empty waiver (explains why deterministic is impossible)
    and a sentinel_set path for drift gating.  Missing either is a validation error.
    """

    type: JudgeMode = JudgeMode.DETERMINISTIC
    waiver: str = ""  # rationale for LLM judge; mandatory when type=llm
    sentinel_set: str = ""  # path to sentinel JSONL; mandatory when type=llm

    @model_validator(mode="before")
    @classmethod
    def _validate_llm_waiver(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        mode = data.get("type", JudgeMode.DETERMINISTIC)
        if mode == JudgeMode.LLM or mode == "llm":
            if not data.get("waiver"):
                raise ValueError("LLM judge policy requires non-empty 'waiver'")
            if not data.get("sentinel_set"):
                raise ValueError("LLM judge policy requires 'sentinel_set' path")
        return data


class TaskManifest(Model):
    """Declared anatomy of a Terminal-Bench task directory."""

    required: tuple[str, ...] = tuple(sorted(REQUIRED))
    optional: tuple[str, ...] = tuple(sorted(OPTIONAL))


def load_task_judge_policy(root: Path) -> TaskJudgePolicy:
    """Parse judge: block from root/task.yaml; return TaskJudgePolicy with defaults."""
    import yaml  # harness edge; contracts/ never imports yaml

    task_yaml = root / "task.yaml"
    if not task_yaml.exists():
        return TaskJudgePolicy()
    data = yaml.safe_load(task_yaml.read_text()) or {}
    judge_block = data.get("judge", {})
    if not isinstance(judge_block, dict):
        return TaskJudgePolicy()
    return TaskJudgePolicy.model_validate(judge_block)
