"""Rubric monotonicity property tests (C4.G1, S4.20).

Property: better final state NEVER scores lower (binary or partial credit).
Tests synthetic reward functions against monotonic invariant.
0 flake across 3 seeds required.
"""

from __future__ import annotations

import random

import pytest

# ---------------------------------------------------------------------------
# Synthetic rubric functions (stand-ins for real task rubrics)
# ---------------------------------------------------------------------------


def binary_rubric(passed_tests: int, total_tests: int) -> float:
    """Binary: all-or-nothing; 1.0 iff all tests pass."""
    if total_tests == 0:
        return 0.0
    return 1.0 if passed_tests == total_tests else 0.0


def partial_credit_rubric(passed_tests: int, total_tests: int) -> float:
    """Partial credit: linear interpolation."""
    if total_tests == 0:
        return 0.0
    return passed_tests / total_tests


def monotonic_rubric(score_a: float, score_b: float) -> bool:
    """True iff better state (higher passed) yields >= score (monotonic property)."""
    return score_b >= score_a


# ---------------------------------------------------------------------------
# Monotonicity property tests
# ---------------------------------------------------------------------------


class TestBinaryRubricMonotonic:
    def test_zero_tests_passes(self) -> None:
        assert binary_rubric(0, 0) == 0.0

    def test_full_pass(self) -> None:
        assert binary_rubric(5, 5) == 1.0

    def test_partial_fail(self) -> None:
        assert binary_rubric(4, 5) == 0.0

    @pytest.mark.parametrize("seed", [0, 1, 2])
    def test_monotonic_across_3_seeds(self, seed: int) -> None:
        """Better state never scores lower — 0 flake across 3 seeds (C4.G1)."""
        rng = random.Random(seed)
        total = rng.randint(1, 20)
        for n_a in range(total + 1):
            for n_b in range(n_a, total + 1):  # n_b >= n_a
                score_a = binary_rubric(n_a, total)
                score_b = binary_rubric(n_b, total)
                # special case: binary jumps only at n==total, so non-final states are 0
                # monotonicity: n_b >= n_a AND n_b==total => score_b >= score_a
                if n_b == total:
                    assert score_b >= score_a, (
                        f"seed={seed} n_a={n_a} n_b={n_b}: {score_b} < {score_a}"
                    )
                else:
                    # non-total states all score 0
                    assert score_b == score_a == 0.0


class TestPartialCreditRubricMonotonic:
    def test_zero_total(self) -> None:
        assert partial_credit_rubric(0, 0) == 0.0

    def test_linear_scale(self) -> None:
        assert partial_credit_rubric(3, 10) == pytest.approx(0.3)

    def test_full_credit(self) -> None:
        assert partial_credit_rubric(10, 10) == pytest.approx(1.0)

    @pytest.mark.parametrize("seed", [0, 1, 2])
    def test_monotonic_across_3_seeds(self, seed: int) -> None:
        """Partial credit: more passed => higher or equal score (strict monotonic)."""
        rng = random.Random(seed)
        total = rng.randint(1, 20)
        scores = [partial_credit_rubric(n, total) for n in range(total + 1)]
        for i in range(len(scores) - 1):
            assert scores[i + 1] >= scores[i], (
                f"seed={seed} total={total} i={i}: {scores[i + 1]} < {scores[i]}"
            )


class TestMonotonicHelper:
    def test_same_score_is_monotonic(self) -> None:
        assert monotonic_rubric(0.5, 0.5) is True

    def test_improvement_is_monotonic(self) -> None:
        assert monotonic_rubric(0.3, 0.9) is True

    def test_regression_not_monotonic(self) -> None:
        assert monotonic_rubric(0.9, 0.3) is False


class TestRewardAggregationMonotonic:
    """Better rollout reward => better final_reward aggregate (monotonic)."""

    @pytest.mark.parametrize("seed", [0, 1, 2])
    def test_max_reward_monotonic(self, seed: int) -> None:
        rng = random.Random(seed)
        rewards_a = [rng.uniform(0.0, 0.5) for _ in range(5)]
        rewards_b = [*rewards_a, rng.uniform(0.5, 1.0)]  # strictly more rewarding
        assert max(rewards_b) >= max(rewards_a)

    @pytest.mark.parametrize("seed", [0, 1, 2])
    def test_sum_reward_monotonic(self, seed: int) -> None:
        rng = random.Random(seed)
        rewards_a = [rng.uniform(0.0, 0.5) for _ in range(5)]
        extra = rng.uniform(0.0, 1.0)
        rewards_b = [*rewards_a, extra]
        assert sum(rewards_b) >= sum(rewards_a)
