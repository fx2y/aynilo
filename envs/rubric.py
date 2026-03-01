"""Rubric adapter: DeterministicJudge → RewardBundle (C4.W2.T3).

Maps run-tests/pytest outcomes to verify score + metrics via judge stack.
LLM fallback only with explicit args pins; weight=0 entries are metric-only.
Reuses DeterministicJudge.run + evaluate_bundle; no bespoke exit-code logic here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from judge.deterministic import DeterministicJudge
from judge.reasons import normalize_reason
from judge.reward import RewardBundle, evaluate_bundle
from judge.types import JudgeVerdict


def _pass_fn(verdict: JudgeVerdict) -> float:
    """Binary pass score from verdict."""
    return 1.0 if verdict.passed else 0.0


def _latency_fn(verdict: JudgeVerdict) -> float:
    """Latency signal: 0.0 when unavailable (metric-only)."""
    return float(verdict.details.get("latency_s", 0.0))


def build_task_bundle(verdict: JudgeVerdict) -> RewardBundle:
    """Build RewardBundle from a JudgeVerdict.

    - pass: weight=1.0 (affects reward)
    - latency: weight=0.0 (metric-only; never affects reward)
    """
    return [
        ("pass", 1.0, lambda **_: _pass_fn(verdict)),
        ("latency", 0.0, lambda **_: _latency_fn(verdict)),
    ]


def judge_and_score(
    task_dir: Path,
    *,
    timeout_s: int = 300,
    artifacts_dir: Path | None = None,
    ctx: dict[str, Any] | None = None,
) -> tuple[float, dict[str, float], JudgeVerdict]:
    """Run DeterministicJudge; evaluate bundle; return (reward, metrics, verdict).

    Pure orchestration: no side effects beyond judge artifact writes.
    """
    judge = DeterministicJudge()
    verdict = judge.run(task_dir, timeout_s=timeout_s, artifacts_dir=artifacts_dir)
    bundle = build_task_bundle(verdict)
    reward, metrics = evaluate_bundle(bundle, ctx or {})
    return reward, metrics, verdict


def normalize_exit_to_reason(
    exit_code: int, *, timed_out: bool = False, env_error: bool = False
) -> str:
    """Map raw exit conditions to canonical reason string. Reuses judge.reasons."""
    return normalize_reason(exit_code=exit_code, timed_out=timed_out, env_error=env_error).value
