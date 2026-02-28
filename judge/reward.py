"""Reward bundle: metrics always run; only non-zero weights affect reward.

Pattern from Verifiers: (name, weight, fn) triples; weight=0 = metric-only.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

# Reward function signature: accepts **ctx kwargs; returns float.
RewardFn = Callable[..., float]

# Bundle entry: (name, weight, fn). weight=0 → metric-only, never affects reward.
RewardEntry = tuple[str, float, RewardFn]
RewardBundle = list[RewardEntry]


def evaluate_bundle(
    bundle: RewardBundle,
    ctx: dict[str, Any],
) -> tuple[float, dict[str, float]]:
    """Execute all functions; sum weighted results for reward; always emit metrics.

    Returns (reward, metrics) where metrics contains ALL function outputs.
    """
    metrics: dict[str, float] = {}
    reward = 0.0
    for name, weight, fn in bundle:
        value = float(fn(**ctx))
        metrics[name] = value
        if weight:
            reward += weight * value
    return reward, metrics
