"""Judge failure taxonomy: normalize raw exit conditions -> JudgeReason.

Single normalization point; keeps all callers uniform.
"""

from __future__ import annotations

from judge.types import JudgeReason


def normalize_reason(
    *,
    exit_code: int,
    timed_out: bool = False,
    env_error: bool = False,
) -> JudgeReason:
    """Map infra exit conditions to a canonical JudgeReason.

    Priority: env_error > timed_out > exit_code.
    """
    if env_error:
        return JudgeReason.ENV_ERROR
    if timed_out:
        return JudgeReason.TIMEOUT
    if exit_code == 0:
        return JudgeReason.PASS
    return JudgeReason.TEST_FAIL
