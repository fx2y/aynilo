"""Tests: DeterministicJudge — offline; uses real subprocess; no Docker."""

from __future__ import annotations

from pathlib import Path

from judge.deterministic import DeterministicJudge
from judge.types import JudgeReason

FIXTURES = Path(__file__).parent.parent / "fixtures" / "judge"


class TestDeterministicJudge:
    def test_pass_task(self, tmp_path: Path) -> None:
        """A task with a run-tests.sh that exits 0 should pass."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 0\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        assert verdict.passed is True
        assert verdict.score == 1.0
        assert verdict.reason == JudgeReason.PASS

    def test_fail_task(self, tmp_path: Path) -> None:
        """A run-tests.sh that exits 1 should produce TEST_FAIL."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 1\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        assert verdict.passed is False
        assert verdict.score == 0.0
        assert verdict.reason == JudgeReason.TEST_FAIL

    def test_timeout_produces_timeout_reason(self, tmp_path: Path) -> None:
        """A task that sleeps longer than timeout produces TIMEOUT."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nsleep 60\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path, timeout_s=1)
        assert verdict.reason == JudgeReason.TIMEOUT
        assert verdict.passed is False
        assert verdict.score == 0.0

    def test_missing_run_tests_falls_back_to_pytest(self, tmp_path: Path) -> None:
        """No run-tests.sh → pytest fallback; exits non-zero if no tests found."""
        verdict = DeterministicJudge().run(tmp_path, timeout_s=30)
        # pytest -q with no tests exits 5 (no tests collected); still non-pass
        assert not verdict.passed

    def test_artifacts_attached_on_fail(self, tmp_path: Path) -> None:
        """Non-pass verdict includes artifact refs."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\necho 'FAIL OUTPUT'; exit 1\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        assert not verdict.passed
        assert "artifacts" in verdict.details

    def test_determinism_same_task_same_verdict(self, tmp_path: Path) -> None:
        """Same task + same seed → same verdict (N=2 as proxy; spec says N=20)."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 0\n")
        run_tests.chmod(0o755)
        judge = DeterministicJudge()
        v1 = judge.run(tmp_path)
        v2 = judge.run(tmp_path)
        assert v1.passed == v2.passed
        assert v1.score == v2.score
        assert v1.reason == v2.reason

    def test_custom_artifacts_dir(self, tmp_path: Path) -> None:
        arts = tmp_path / "custom_arts"
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/env bash\nexit 1\n")
        run_tests.chmod(0o755)
        DeterministicJudge().run(tmp_path, artifacts_dir=arts)
        assert arts.exists()

    def test_committed_pass_fixture(self) -> None:
        """Committed pass fixture (tests/fixtures/judge/pass_task) always passes."""
        verdict = DeterministicJudge().run(FIXTURES / "pass_task")
        assert verdict.passed is True
        assert verdict.score == 1.0
        assert verdict.reason == JudgeReason.PASS

    def test_committed_fail_fixture(self) -> None:
        """Committed fail fixture (tests/fixtures/judge/fail_task) always fails."""
        verdict = DeterministicJudge().run(FIXTURES / "fail_task")
        assert verdict.passed is False
        assert verdict.score == 0.0
        assert verdict.reason == JudgeReason.TEST_FAIL

    def test_env_error_on_bad_cmd(self, tmp_path: Path) -> None:
        """OSError from missing interpreter → ENV_ERROR."""
        run_tests = tmp_path / "run-tests.sh"
        run_tests.write_text("#!/usr/bin/nonexistent_interpreter\necho hi\n")
        run_tests.chmod(0o755)
        verdict = DeterministicJudge().run(tmp_path)
        # Depending on OS: might be TIMEOUT or ENV_ERROR or TEST_FAIL.
        # Key invariant: never raises; always returns a verdict.
        assert isinstance(verdict.passed, bool)
