"""JudgeSpec v0.1: deterministic-first; LLM judge only when explicitly configured.

Model hierarchy:
  DeterministicJudgeConfig — no config needed; exit code is truth.
  LLMJudgeConfig           — model + rubric pin + self-consistency.
  JudgeSpec                — top-level versioned CID model; composes the above.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import model_validator

from contracts.base import Model, Versioned
from contracts.ids import ensure_cid


class JudgeMode(StrEnum):
    DETERMINISTIC = "deterministic"
    LLM = "llm"


class DeterministicJudgeConfig(Model):
    """Config for deterministic judge: exit code is truth; no tunable knobs."""

    pass  # intentionally empty — deterministic needs no parameters


class LLMJudgeConfig(Model):
    """Config for LLM judge: pinned model + rubric + self-consistency budget."""

    model: str  # e.g. "gpt-4.1-mini"; must be pinned, no "latest"
    rubric_id: str  # e.g. "rubric/v1"; hash-stable rubric reference
    n: int = 3  # self-consistency samples; median aggregation

    @model_validator(mode="before")
    @classmethod
    def _require_non_empty(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if not data.get("model"):
            raise ValueError("LLM judge requires pinned 'model'")
        if not data.get("rubric_id"):
            raise ValueError("LLM judge requires pinned 'rubric_id'")
        return data


class JudgeSpec(Versioned):
    """Global judge configuration: mode + mode-specific subconfig."""

    judge_id: str = ""
    mode: JudgeMode = JudgeMode.DETERMINISTIC
    deterministic: DeterministicJudgeConfig = DeterministicJudgeConfig()
    llm: LLMJudgeConfig | None = None

    @model_validator(mode="before")
    @classmethod
    def _validate_llm(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        mode = data.get("mode")
        if mode == JudgeMode.LLM or mode == "llm":
            llm = data.get("llm")
            if not llm:
                raise ValueError(
                    "LLM judge requires 'llm' config with pinned 'model' and 'rubric_id'"
                )
            if isinstance(llm, dict):
                if not llm.get("model"):
                    raise ValueError("LLM judge requires pinned 'model'")
                if not llm.get("rubric_id"):
                    raise ValueError("LLM judge requires pinned 'rubric_id'")
        return data

    @model_validator(mode="after")
    def _compute_cid(self) -> JudgeSpec:
        data = self.model_dump(mode="json")
        object.__setattr__(self, "judge_id", ensure_cid(data, "judge_id", "schema_version"))
        return self

    @property
    def is_deterministic(self) -> bool:
        return self.mode == JudgeMode.DETERMINISTIC
