"""Deterministic judge: exit code is truth; hard timeout; offline by design.

run-tests.sh takes priority; falls back to pytest -q.
Identical task + seed → identical verdict (repeatability guaranteed by exit code).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from judge.artifacts import collect_judge_artifacts
from judge.reasons import normalize_reason
from judge.types import JudgeReason, JudgeVerdict

_DEFAULT_TIMEOUT = 300
_PYTEST_BASE_CMD = ["python", "-m", "pytest", "-q", "--maxfail=1"]


def _pytest_cmd(artifacts_dir: Path) -> list[str]:
    """Build pytest argv with junitxml bound to artifacts_dir (C3.W2.T5)."""
    return [*_PYTEST_BASE_CMD, f"--junitxml={artifacts_dir / 'junit.xml'}"]


class DeterministicJudge:
    """Run task tests offline; emit a typed JudgeVerdict.

    Uses run-tests.sh if present; else falls back to pytest -q.
    Artifacts captured on non-pass; stdout/stderr always tailed.
    """

    def run(
        self,
        task_dir: Path,
        *,
        timeout_s: int = _DEFAULT_TIMEOUT,
        artifacts_dir: Path | None = None,
    ) -> JudgeVerdict:
        """Execute tests in task_dir; return JudgeVerdict.

        Args:
            task_dir: Root of the Terminal-Bench task directory.
            timeout_s: Hard wall-clock timeout in seconds.
            artifacts_dir: Where to write triage artifacts (defaults to task_dir/artifacts).
        """
        if artifacts_dir is None:
            artifacts_dir = task_dir / "artifacts"

        run_tests = task_dir / "run-tests.sh"
        cmd = ["bash", str(run_tests)] if run_tests.exists() else _pytest_cmd(artifacts_dir)

        timed_out = False
        env_error = False
        stdout = ""
        stderr = ""
        exit_code = -1

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(task_dir),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            exit_code = proc.returncode
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            stdout = (
                (exc.stdout or b"").decode(errors="replace")
                if isinstance(exc.stdout, bytes)
                else (exc.stdout or "")
            )
            stderr = (
                (exc.stderr or b"").decode(errors="replace")
                if isinstance(exc.stderr, bytes)
                else (exc.stderr or "")
            )
        except OSError as exc:
            env_error = True
            stderr = str(exc)

        reason = normalize_reason(exit_code=exit_code, timed_out=timed_out, env_error=env_error)
        passed = reason == JudgeReason.PASS

        artifact_refs: list[str] = []
        details: dict[str, object] = {
            "judge_type": "deterministic",  # C4.K4: always tag for fallback visibility
            "exit_code": exit_code,
            "timed_out": timed_out,
        }

        if not passed:
            refs = collect_judge_artifacts(
                task_dir,
                artifacts_dir,
                stdout=stdout,
                stderr=stderr,
                cmd=cmd,
            )
            details["artifacts"] = refs
            artifact_refs = list(refs.values())
        else:
            # On pass, still collect junit if it exists (for CI triage).
            junit = artifacts_dir / "junit.xml"
            if junit.exists():
                details["junit"] = str(junit)

        return JudgeVerdict(
            passed=passed,
            score=1.0 if passed else 0.0,
            reason=reason,
            details=details,
            artifact_refs=artifact_refs,
        )
