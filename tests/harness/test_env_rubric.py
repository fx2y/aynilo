"""Tests: envs/rubric adapter — DeterministicJudge → RewardBundle (C4.W2.T3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from envs.rubric import build_task_bundle, judge_and_score, normalize_exit_to_reason
from judge.reward import evaluate_bundle
from judge.types import JudgeReason, JudgeVerdict


def _verdict(passed: bool, reason: JudgeReason = JudgeReason.PASS) -> JudgeVerdict:
    return JudgeVerdict(
        passed=passed,
        score=1.0 if passed else 0.0,
        reason=reason,
        details={"judge_type": "deterministic", "exit_code": 0 if passed else 1},
        artifact_refs=[],
    )


class TestBuildTaskBundle:
    def test_pass_entry_weight_one(self) -> None:
        bundle = build_task_bundle(_verdict(True))
        names = [e[0] for e in bundle]
        weights = [e[1] for e in bundle]
        assert "pass" in names
        assert weights[names.index("pass")] == 1.0

    def test_latency_entry_weight_zero(self) -> None:
        bundle = build_task_bundle(_verdict(True))
        names = [e[0] for e in bundle]
        weights = [e[1] for e in bundle]
        assert "latency" in names
        assert weights[names.index("latency")] == 0.0

    def test_pass_verdict_reward_one(self) -> None:
        bundle = build_task_bundle(_verdict(True))
        reward, _ = evaluate_bundle(bundle, {})
        assert reward == pytest.approx(1.0)

    def test_fail_verdict_reward_zero(self) -> None:
        bundle = build_task_bundle(_verdict(False, JudgeReason.TEST_FAIL))
        reward, _ = evaluate_bundle(bundle, {})
        assert reward == pytest.approx(0.0)

    def test_metrics_always_emitted(self) -> None:
        bundle = build_task_bundle(_verdict(True))
        _, metrics = evaluate_bundle(bundle, {})
        assert "pass" in metrics
        assert "latency" in metrics

    def test_latency_not_in_reward(self) -> None:
        """weight=0 latency must NOT affect reward value."""
        v = JudgeVerdict(
            passed=True,
            score=1.0,
            reason=JudgeReason.PASS,
            details={"judge_type": "deterministic", "exit_code": 0, "latency_s": 99.0},
            artifact_refs=[],
        )
        bundle = build_task_bundle(v)
        reward, _ = evaluate_bundle(bundle, {})
        assert reward == pytest.approx(1.0)


class TestNormalizeExitToReason:
    def test_zero_exit_is_pass(self) -> None:
        assert normalize_exit_to_reason(0) == "PASS"

    def test_nonzero_exit_is_test_fail(self) -> None:
        assert normalize_exit_to_reason(1) == "TEST_FAIL"

    def test_timeout_overrides_exit(self) -> None:
        assert normalize_exit_to_reason(1, timed_out=True) == "TIMEOUT"

    def test_env_error_overrides_all(self) -> None:
        assert normalize_exit_to_reason(0, env_error=True) == "ENV_ERROR"


class TestJudgeAndScore:
    def test_pass_task_returns_reward_one(self, tmp_path: Path) -> None:
        (tmp_path / "run-tests.sh").write_text("#!/bin/bash\nexit 0\n")
        (tmp_path / "run-tests.sh").chmod(0o755)
        reward, metrics, verdict = judge_and_score(tmp_path)
        assert reward == pytest.approx(1.0)
        assert verdict.passed
        assert "pass" in metrics

    def test_fail_task_returns_reward_zero(self, tmp_path: Path) -> None:
        (tmp_path / "run-tests.sh").write_text("#!/bin/bash\nexit 1\n")
        (tmp_path / "run-tests.sh").chmod(0o755)
        reward, _metrics, verdict = judge_and_score(tmp_path)
        assert reward == pytest.approx(0.0)
        assert not verdict.passed

    def test_ctx_passed_through(self, tmp_path: Path) -> None:
        (tmp_path / "run-tests.sh").write_text("#!/bin/bash\nexit 0\n")
        (tmp_path / "run-tests.sh").chmod(0o755)
        reward, _metrics, _verdict = judge_and_score(tmp_path, ctx={"extra": 42})
        assert reward == pytest.approx(1.0)

    def test_metrics_contain_pass_and_latency(self, tmp_path: Path) -> None:
        (tmp_path / "run-tests.sh").write_text("#!/bin/bash\nexit 0\n")
        (tmp_path / "run-tests.sh").chmod(0o755)
        _, metrics, _ = judge_and_score(tmp_path)
        assert set(metrics) >= {"pass", "latency"}
