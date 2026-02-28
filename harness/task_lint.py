"""Task linter: prove a TB task is runnable before Harbor sees it.

Stage order: validate manifest -> build -> oracle -> tests.
Fails at first bad stage with explicit reason + logs.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from harness.taskdir import validate_task_dir


def run_oracle(root: Path) -> tuple[bool, str]:
    """Run solution.sh; return (passed, stderr_tail). Skip if no solution.sh."""
    script = root / "solution.sh"
    if not script.exists():
        return True, ""
    proc = subprocess.run(
        ["bash", "solution.sh"],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stderr[-2000:]


def run_task_tests(root: Path, *, timeout: int = 300) -> tuple[bool, str]:
    """Run run-tests.sh (or pytest) under timeout; return (passed, stderr_tail)."""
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
        return proc.returncode == 0, proc.stderr[-2000:]
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT after {timeout}s"


def _docker_build(root: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        ["docker", "compose", "build"],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stderr[-2000:]


def lint_task(root: Path, *, skip_build: bool = False) -> dict[str, Any]:
    """Lint a TB task dir; return structured result with stage, passed, and logs.

    skip_build=True for unit tests where Docker is unavailable.
    """
    result: dict[str, Any] = {"root": str(root), "passed": False, "stage": None, "logs": ""}

    td = validate_task_dir(root)
    if not td.valid:
        result["stage"] = "manifest"
        result["logs"] = f"missing: {', '.join(td.missing)}"
        return result

    if not skip_build:
        ok, logs = _docker_build(root)
        if not ok:
            result["stage"] = "build"
            result["logs"] = logs
            return result

    ok, logs = run_oracle(root)
    if not ok:
        result["stage"] = "oracle"
        result["logs"] = logs
        return result

    ok, logs = run_task_tests(root)
    if not ok:
        result["stage"] = "tests"
        result["logs"] = logs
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
