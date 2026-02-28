"""Tests: judge/types.py + judge/reasons.py."""

from __future__ import annotations

import pytest

from judge.reasons import normalize_reason
from judge.types import JudgeReason, JudgeVerdict


class TestJudgeReason:
    def test_enum_members_exist(self) -> None:
        for member in (
            "PASS",
            "TEST_FAIL",
            "TIMEOUT",
            "ENV_ERROR",
            "LLM_JUDGE_PARSE",
            "LLM_JUDGE_DRIFT",
        ):
            assert hasattr(JudgeReason, member)

    def test_string_values(self) -> None:
        assert JudgeReason.PASS == "PASS"
        assert JudgeReason.TEST_FAIL == "TEST_FAIL"


class TestNormalizeReason:
    def test_pass_on_zero_exit(self) -> None:
        assert normalize_reason(exit_code=0) == JudgeReason.PASS

    def test_test_fail_on_nonzero(self) -> None:
        assert normalize_reason(exit_code=1) == JudgeReason.TEST_FAIL
        assert normalize_reason(exit_code=2) == JudgeReason.TEST_FAIL

    def test_timeout_priority(self) -> None:
        assert normalize_reason(exit_code=0, timed_out=True) == JudgeReason.TIMEOUT
        assert normalize_reason(exit_code=1, timed_out=True) == JudgeReason.TIMEOUT

    def test_env_error_highest_priority(self) -> None:
        assert (
            normalize_reason(exit_code=0, timed_out=True, env_error=True) == JudgeReason.ENV_ERROR
        )
        assert normalize_reason(exit_code=1, env_error=True) == JudgeReason.ENV_ERROR


class TestJudgeVerdict:
    def test_pass_verdict(self) -> None:
        v = JudgeVerdict(passed=True, score=1.0, reason=JudgeReason.PASS)
        assert v.passed is True
        assert v.score == 1.0
        assert v.reason == JudgeReason.PASS
        assert v.details == {}
        assert v.artifact_refs == []

    def test_fail_verdict(self) -> None:
        v = JudgeVerdict(passed=False, score=0.0, reason=JudgeReason.TEST_FAIL)
        assert not v.passed

    def test_frozen(self) -> None:
        v = JudgeVerdict(passed=True, score=1.0, reason=JudgeReason.PASS)
        from pydantic import ValidationError

        with pytest.raises((ValidationError, TypeError)):
            v.passed = False  # type: ignore[misc]

    def test_dump_roundtrip(self) -> None:
        v = JudgeVerdict(passed=True, score=1.0, reason=JudgeReason.PASS, details={"x": 1})
        d = v.model_dump(mode="json")
        assert d["reason"] == "PASS"
        assert d["passed"] is True
        v2 = JudgeVerdict.model_validate(d)
        assert v2.score == v.score
