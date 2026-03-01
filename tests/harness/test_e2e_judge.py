"""E2E: deterministic judge repeatability + waiver gate enforcement.

Proves same task → same verdict (C3.G1) and waiver gate (C3.G2).
No network, no Docker, no live models required.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from harness.task_manifest import TaskJudgePolicy, load_task_judge_policy
from judge.deterministic import DeterministicJudge
from judge.types import JudgeReason


class TestDeterministicRepeatability:
    """Same task + same content → identical verdict on N runs."""

    def test_pass_task_stable_n5(self, tmp_path: Path) -> None:
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 0\n")
        run_tests.chmod(0o755)
        judge = DeterministicJudge()
        verdicts = [judge.run(tmp_path) for _ in range(5)]
        reasons = {v.reason for v in verdicts}
        scores = {v.score for v in verdicts}
        assert reasons == {JudgeReason.PASS}
        assert scores == {1.0}

    def test_fail_task_stable_n5(self, tmp_path: Path) -> None:
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 1\n")
        run_tests.chmod(0o755)
        judge = DeterministicJudge()
        verdicts = [judge.run(tmp_path) for _ in range(5)]
        reasons = {v.reason for v in verdicts}
        scores = {v.score for v in verdicts}
        assert reasons == {JudgeReason.TEST_FAIL}
        assert scores == {0.0}

    def test_default_reward_binary(self, tmp_path: Path) -> None:
        """Default reward is 1.0 or 0.0; no shaping."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 0\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        assert verdict.score in {0.0, 1.0}


class TestWaiverGate:
    """C3.G2: type: llm without waiver + sentinel_set is a validation error."""

    def test_llm_without_waiver_raises_before_execution(self) -> None:
        with pytest.raises(ValidationError, match="waiver"):
            TaskJudgePolicy(type="llm", sentinel_set="sentinels/v1.jsonl")  # type: ignore[arg-type]

    def test_llm_without_sentinel_raises_before_execution(self) -> None:
        with pytest.raises(ValidationError, match="sentinel_set"):
            TaskJudgePolicy(type="llm", waiver="open-ended task")  # type: ignore[arg-type]

    def test_llm_with_waiver_and_sentinel_is_valid(self) -> None:
        p = TaskJudgePolicy(
            type="llm",  # type: ignore[arg-type]
            waiver="semantic; no executable oracle",
            sentinel_set="sentinels/v1.jsonl",
        )
        assert p.waiver

    def test_deterministic_default_never_calls_llm(self, tmp_path: Path) -> None:
        """A task without judge block defaults to deterministic; no LLM ever invoked."""
        (tmp_path / "task.yaml").write_text("id: smoke\n")
        policy = load_task_judge_policy(tmp_path)
        assert policy.type.value == "deterministic"
        # Verification: DeterministicJudge runs without LLM credentials.
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 0\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        assert verdict.passed

    def test_load_llm_policy_from_task_yaml_with_waiver(self, tmp_path: Path) -> None:
        (tmp_path / "sentinels").mkdir()
        (tmp_path / "sentinels" / "v1.jsonl").write_text('{"task_id":"t","score":1.0}\n')
        (tmp_path / "task.yaml").write_text(
            "judge:\n  type: llm\n  waiver: 'open-ended'\n  sentinel_set: 'sentinels/v1.jsonl'\n"
        )
        policy = load_task_judge_policy(tmp_path)
        assert policy.type.value == "llm"
        assert policy.waiver == "open-ended"


class TestCommittedFixtures:
    """C3.W5.T4: complete committed fixture matrix (pass, fail, timeout, llm-no-waiver)."""

    FIXTURES = Path(__file__).parent.parent / "fixtures" / "judge"

    def test_committed_timeout_fixture(self) -> None:
        """Committed timeout_task fixture produces TIMEOUT with short timeout_s."""
        verdict = DeterministicJudge().run(self.FIXTURES / "timeout_task", timeout_s=1)
        assert verdict.reason == JudgeReason.TIMEOUT
        assert verdict.passed is False
        assert verdict.score == 0.0

    def test_committed_llm_no_waiver_raises_at_policy_load(self) -> None:
        """Committed llm_no_waiver_task fixture fails closed at policy load (C3.W1.T4)."""
        from pydantic import ValidationError

        with pytest.raises(ValidationError, match="waiver"):
            load_task_judge_policy(self.FIXTURES / "llm_no_waiver_task")
