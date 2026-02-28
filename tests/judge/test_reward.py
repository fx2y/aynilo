"""Tests: judge/reward.py - RewardBundle, evaluate_bundle."""

from __future__ import annotations

from judge.reward import RewardBundle, evaluate_bundle


def _r_pass(state: dict | None = None, **_: object) -> float:  # type: ignore[type-arg]
    return 1.0 if (state or {}).get("passed") else 0.0


def _m_steps(state: dict | None = None, **_: object) -> float:  # type: ignore[type-arg]
    return float((state or {}).get("steps", 0))


class TestEvaluateBundle:
    def test_empty_bundle(self) -> None:
        reward, metrics = evaluate_bundle([], {})
        assert reward == 0.0
        assert metrics == {}

    def test_single_weighted(self) -> None:
        bundle: RewardBundle = [("pass", 1.0, _r_pass)]
        reward, metrics = evaluate_bundle(bundle, {"state": {"passed": True}})
        assert reward == 1.0
        assert metrics["pass"] == 1.0

    def test_weight_zero_metric_only(self) -> None:
        bundle: RewardBundle = [("pass", 1.0, _r_pass), ("steps", 0.0, _m_steps)]
        reward, metrics = evaluate_bundle(bundle, {"state": {"passed": True, "steps": 42}})
        assert reward == 1.0  # steps weight=0; no contribution
        assert metrics["steps"] == 42.0
        assert metrics["pass"] == 1.0

    def test_toggling_metric_weight_does_not_change_reward_unless_nonzero(self) -> None:
        ctx = {"state": {"passed": True, "steps": 10}}
        b_zero: RewardBundle = [("pass", 1.0, _r_pass), ("steps", 0.0, _m_steps)]
        b_nonzero: RewardBundle = [("pass", 1.0, _r_pass), ("steps", 0.5, _m_steps)]
        r0, m0 = evaluate_bundle(b_zero, ctx)
        r1, m1 = evaluate_bundle(b_nonzero, ctx)
        assert r0 != r1  # weight changed → reward changed
        assert m0["steps"] == m1["steps"]  # metric always same

    def test_multiple_weighted(self) -> None:
        bundle: RewardBundle = [("a", 0.5, lambda **_: 1.0), ("b", 0.5, lambda **_: 1.0)]  # type: ignore[misc]
        reward, _ = evaluate_bundle(bundle, {})
        assert abs(reward - 1.0) < 1e-9

    def test_fail_case(self) -> None:
        bundle: RewardBundle = [("pass", 1.0, _r_pass)]
        reward, metrics = evaluate_bundle(bundle, {"state": {"passed": False}})
        assert reward == 0.0
        assert metrics["pass"] == 0.0
