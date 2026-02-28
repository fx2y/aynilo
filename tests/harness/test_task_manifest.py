"""Tests: TaskJudgePolicy + load_task_judge_policy (task-local judge policy)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from contracts.judge import JudgeMode
from harness.task_manifest import TaskJudgePolicy, load_task_judge_policy

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tasks"


class TestTaskJudgePolicy:
    def test_default_is_deterministic(self) -> None:
        p = TaskJudgePolicy()
        assert p.type == JudgeMode.DETERMINISTIC
        assert p.waiver == ""
        assert p.sentinel_set == ""

    def test_deterministic_needs_no_waiver(self) -> None:
        p = TaskJudgePolicy(type=JudgeMode.DETERMINISTIC)
        assert p.type == JudgeMode.DETERMINISTIC

    def test_llm_requires_waiver(self) -> None:
        with pytest.raises(ValidationError, match="waiver"):
            TaskJudgePolicy(type=JudgeMode.LLM, sentinel_set="sentinels/v1.jsonl")

    def test_llm_requires_sentinel_set(self) -> None:
        with pytest.raises(ValidationError, match="sentinel_set"):
            TaskJudgePolicy(type=JudgeMode.LLM, waiver="open-ended task")

    def test_llm_valid_with_waiver_and_sentinel(self) -> None:
        p = TaskJudgePolicy(
            type=JudgeMode.LLM,
            waiver="semantic; no executable oracle",
            sentinel_set="sentinels/v1.jsonl",
        )
        assert p.type == JudgeMode.LLM
        assert p.waiver == "semantic; no executable oracle"
        assert p.sentinel_set == "sentinels/v1.jsonl"

    def test_frozen(self) -> None:
        p = TaskJudgePolicy()
        with pytest.raises(ValidationError):
            p.type = JudgeMode.LLM  # type: ignore[misc]

    def test_extra_forbidden(self) -> None:
        with pytest.raises(ValidationError):
            TaskJudgePolicy.model_validate({"type": "deterministic", "bogus": True})


class TestLoadTaskJudgePolicy:
    def test_smoke_ok_deterministic(self) -> None:
        p = load_task_judge_policy(FIXTURES / "smoke_ok")
        assert p.type == JudgeMode.DETERMINISTIC

    def test_missing_task_yaml_returns_default(self, tmp_path: Path) -> None:
        p = load_task_judge_policy(tmp_path)
        assert p.type == JudgeMode.DETERMINISTIC
        assert p.waiver == ""

    def test_missing_judge_block_returns_default(self, tmp_path: Path) -> None:
        (tmp_path / "task.yaml").write_text("id: x\nprompt: hello\n")
        p = load_task_judge_policy(tmp_path)
        assert p.type == JudgeMode.DETERMINISTIC

    def test_llm_block_with_waiver_and_sentinel(self, tmp_path: Path) -> None:
        (tmp_path / "task.yaml").write_text(
            "judge:\n  type: llm\n  waiver: 'open-ended'\n  sentinel_set: 'sentinels/v1.jsonl'\n"
        )
        p = load_task_judge_policy(tmp_path)
        assert p.type == JudgeMode.LLM
        assert p.waiver == "open-ended"
        assert p.sentinel_set == "sentinels/v1.jsonl"

    def test_llm_without_waiver_raises(self, tmp_path: Path) -> None:
        (tmp_path / "task.yaml").write_text(
            "judge:\n  type: llm\n  sentinel_set: 'sentinels/v1.jsonl'\n"
        )
        with pytest.raises(ValidationError, match="waiver"):
            load_task_judge_policy(tmp_path)

    def test_llm_without_sentinel_raises(self, tmp_path: Path) -> None:
        (tmp_path / "task.yaml").write_text("judge:\n  type: llm\n  waiver: 'open-ended'\n")
        with pytest.raises(ValidationError, match="sentinel_set"):
            load_task_judge_policy(tmp_path)
