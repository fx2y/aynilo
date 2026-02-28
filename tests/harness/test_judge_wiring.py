"""Tests: attach_verdict + normalize_verdict wiring in harness/normalize.py.

Infra status (RunStatus) must remain untouched; verdict is a separate payload.
"""

from __future__ import annotations

from harness.normalize import attach_verdict, normalize_verdict, trace_row_from_event
from judge.types import JudgeReason, JudgeVerdict

_CTX = dict(task_id="t1", task_version="v1", agent_id="a1", model_id="m1")

_PASS_VERDICT = JudgeVerdict(passed=True, score=1.0, reason=JudgeReason.PASS)
_FAIL_VERDICT = JudgeVerdict(passed=False, score=0.0, reason=JudgeReason.TEST_FAIL)


class TestAttachVerdict:
    def test_verdict_key_added(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        verdict_dict = _PASS_VERDICT.model_dump(mode="json")
        new_row = attach_verdict(row, verdict_dict)
        assert "judge" in new_row
        assert new_row["judge"]["passed"] is True

    def test_does_not_mutate_original(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        orig_judge = row.get("judge")
        verdict_dict = _PASS_VERDICT.model_dump(mode="json")
        attach_verdict(row, verdict_dict)
        assert row.get("judge") == orig_judge  # original unchanged

    def test_preserves_existing_fields(self) -> None:
        row = trace_row_from_event({"tool": "bash", "reward": 1.0}, step=3, **_CTX)
        verdict_dict = _PASS_VERDICT.model_dump(mode="json")
        new_row = attach_verdict(row, verdict_dict)
        assert new_row["tool"] == "bash"
        assert new_row["reward"] == 1.0
        assert new_row["step"] == 3

    def test_fail_verdict_attached(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        verdict_dict = _FAIL_VERDICT.model_dump(mode="json")
        new_row = attach_verdict(row, verdict_dict)
        assert new_row["judge"]["reason"] == "TEST_FAIL"
        assert new_row["judge"]["passed"] is False

    def test_infra_status_not_in_verdict_row(self) -> None:
        """Verdict payload never touches RunStatus — different semantic layer."""
        verdict_dict = _PASS_VERDICT.model_dump(mode="json")
        assert "status" not in verdict_dict  # JudgeVerdict has no RunStatus field


class TestNormalizeVerdict:
    def test_strips_none_values(self) -> None:
        raw = {
            "passed": True,
            "score": 1.0,
            "reason": "PASS",
            "details": None,
            "artifact_refs": None,
        }
        normalized = normalize_verdict(raw)
        assert "details" not in normalized
        assert "artifact_refs" not in normalized

    def test_keeps_non_none(self) -> None:
        raw = {"passed": True, "score": 1.0, "reason": "PASS", "details": {}}
        normalized = normalize_verdict(raw)
        assert normalized["details"] == {}
        assert normalized["passed"] is True

    def test_full_verdict_dump(self) -> None:
        dump = _PASS_VERDICT.model_dump(mode="json")
        normalized = normalize_verdict(dump)
        assert normalized["passed"] is True
        assert normalized["score"] == 1.0


class TestTraceRowJudgeField:
    def test_judge_field_default_none(self) -> None:
        row = trace_row_from_event({}, step=0, **_CTX)
        assert row["judge"] is None

    def test_judge_field_from_event(self) -> None:
        verdict_data = {"passed": True, "score": 1.0}
        row = trace_row_from_event({"judge": verdict_data}, step=0, **_CTX)
        assert row["judge"] == verdict_data
