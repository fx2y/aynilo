"""JudgeSpec v0.1: deterministic-first; LLM judge only when explicitly configured."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import model_validator

from contracts.base import Versioned
from contracts.ids import cid_body


class JudgeMode(StrEnum):
    DETERMINISTIC = "deterministic"
    LLM = "llm"


class JudgeSpec(Versioned):
    judge_id: str = ""
    mode: JudgeMode = JudgeMode.DETERMINISTIC
    model: str = ""
    prompt_ref: str = ""
    consistency_samples: int = 1

    @model_validator(mode="before")
    @classmethod
    def _validate_llm(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        mode = data.get("mode")
        if mode == JudgeMode.LLM or mode == "llm":
            if not data.get("model"):
                raise ValueError("LLM judge requires pinned 'model'")
            if not data.get("prompt_ref"):
                raise ValueError("LLM judge requires pinned 'prompt_ref'")
        return data

    @model_validator(mode="after")
    def _compute_cid(self) -> JudgeSpec:
        if self.judge_id:
            return self
        data = self.model_dump(mode="json")
        new_id = cid_body(data, "judge_id", "schema_version")
        object.__setattr__(self, "judge_id", new_id)
        return self

    @property
    def is_deterministic(self) -> bool:
        return self.mode == JudgeMode.DETERMINISTIC
