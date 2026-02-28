"""Judge layer types: JudgeReason enum + JudgeVerdict model.

Kept separate from contracts/ (infra-only) — judge semantics belong here.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import Field

from contracts.base import Model


class JudgeReason(StrEnum):
    """Canonical judge outcome reasons — never overload RunStatus."""

    PASS = "PASS"
    TEST_FAIL = "TEST_FAIL"
    TIMEOUT = "TIMEOUT"
    ENV_ERROR = "ENV_ERROR"
    LLM_JUDGE_PARSE = "LLM_JUDGE_PARSE"
    LLM_JUDGE_DRIFT = "LLM_JUDGE_DRIFT"


class JudgeVerdict(Model):
    """Typed verdict payload attached alongside (never replacing) RunStatus."""

    passed: bool
    score: float  # 0.0 or 1.0 for deterministic; [0,1] for LLM
    reason: JudgeReason
    details: dict[str, Any] = Field(default_factory=dict)
    artifact_refs: list[str] = Field(default_factory=list)
