"""Validation tests: extra=forbid, CID integrity, defaults."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from contracts.judge import JudgeMode, JudgeSpec
from contracts.run import RunSpec
from contracts.shared import RunStatus
from contracts.task import TaskSpec

_IMG = "ghcr.io/aynilo/base@sha256:" + "a" * 64


def _task(**kw: object) -> TaskSpec:
    defaults: dict[str, object] = dict(name="t", version="0.1.0", image=_IMG, cmd=["echo"])
    defaults.update(kw)
    return TaskSpec(**defaults)  # type: ignore[arg-type]


class TestExtraForbid:
    def test_task_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            TaskSpec.model_validate(
                {"name": "t", "version": "0.1.0", "image": _IMG, "cmd": ["x"], "bogus": 1}
            )

    def test_run_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            RunSpec.model_validate({"bogus": 99})

    def test_judge_rejects_unknown(self) -> None:
        with pytest.raises(ValidationError):
            JudgeSpec.model_validate({"bogus": "x"})


class TestCIDIntegrity:
    def test_task_id_deterministic(self) -> None:
        t1 = _task()
        t2 = _task()
        assert t1.task_id == t2.task_id

    def test_task_id_changes_with_content(self) -> None:
        t1 = _task(cmd=["echo", "a"])
        t2 = _task(cmd=["echo", "b"])
        assert t1.task_id != t2.task_id


class TestDefaults:
    def test_judge_default_deterministic(self) -> None:
        j = JudgeSpec()
        assert j.mode == JudgeMode.DETERMINISTIC
        assert j.is_deterministic

    def test_judge_llm_requires_model(self) -> None:
        with pytest.raises(Exception, match="model"):
            JudgeSpec(mode=JudgeMode.LLM)

    def test_judge_llm_requires_prompt(self) -> None:
        with pytest.raises(Exception, match="prompt"):
            JudgeSpec(mode=JudgeMode.LLM, model="gpt-4o")

    def test_image_must_be_digest_pinned(self) -> None:
        with pytest.raises(Exception, match="digest-pinned"):
            _task(image="ghcr.io/aynilo/base:latest")

    def test_run_status_enum_values(self) -> None:
        assert RunStatus.SUCCESS.value == "success"
        assert RunStatus.TIMEOUT.value == "timeout"
