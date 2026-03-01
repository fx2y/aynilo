"""Task linter: prove a TB task is runnable before Harbor sees it.

Stage order: validate manifest -> build -> oracle -> tests.
Fails at first bad stage with explicit reason + logs.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from harness.taskdir import validate_task_dir


def _structured_failure(
    stage: str,
    stdout: str = "",
    stderr: str = "",
    logs: str = "",
) -> dict[str, object]:
    """Build structured failure payload (C2.W4.T4)."""
    return {
        "stage": stage,
        "stdout_tail": stdout[-2000:] if stdout else "",
        "stderr_tail": stderr[-2000:] if stderr else logs[-2000:],
        "logs": logs,
    }


def run_oracle(root: Path) -> tuple[bool, str, str]:
    """Run solution.sh; return (passed, stdout_tail, stderr_tail). Skip if no solution.sh."""
    script = root / "solution.sh"
    if not script.exists():
        return True, "", ""
    proc = subprocess.run(
        ["bash", "solution.sh"],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stdout[-2000:], proc.stderr[-2000:]


def run_task_tests(root: Path, *, timeout: int = 300) -> tuple[bool, str, str]:
    """Run run-tests.sh (or pytest) under timeout; return (passed, stdout_tail, stderr_tail)."""
    script = root / "run-tests.sh"
    cmd = ["bash", "run-tests.sh"] if script.exists() else ["pytest", "-q", "--maxfail=1"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
        return proc.returncode == 0, proc.stdout[-2000:], proc.stderr[-2000:]
    except subprocess.TimeoutExpired:
        return False, "", f"TIMEOUT after {timeout}s"


def _docker_build(root: Path) -> tuple[bool, str, str]:
    proc = subprocess.run(
        ["docker", "compose", "build"],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stdout[-2000:], proc.stderr[-2000:]


def lint_task(root: Path, *, skip_build: bool = False) -> dict[str, object]:
    """Lint a TB task dir; return structured result with stage, passed, logs, and tails.

    skip_build=True for unit tests where Docker is unavailable.
    Failure payload includes stdout_tail/stderr_tail for triage (C2.W4.T4).
    """
    result: dict[str, object] = {
        "root": str(root),
        "passed": False,
        "stage": None,
        "logs": "",
        "stdout_tail": "",
        "stderr_tail": "",
    }

    td = validate_task_dir(root)
    if not td.valid:
        result.update(_structured_failure("manifest", logs=f"missing: {', '.join(td.missing)}"))
        return result

    if not skip_build:
        ok, stdout, stderr = _docker_build(root)
        if not ok:
            result.update(_structured_failure("build", stdout=stdout, stderr=stderr))
            return result

    ok, stdout, stderr = run_oracle(root)
    if not ok:
        result.update(_structured_failure("oracle", stdout=stdout, stderr=stderr))
        return result

    ok, stdout, stderr = run_task_tests(root)
    if not ok:
        result.update(_structured_failure("tests", stdout=stdout, stderr=stderr))
        return result

    result["passed"] = True
    result["stage"] = "pass"
    return result


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: python -m harness.task_lint <task_dir>", file=sys.stderr)
        sys.exit(1)
    import json

    res = lint_task(Path(sys.argv[1]))
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
