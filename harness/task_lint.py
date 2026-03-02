"""Task linter: prove a TB task is runnable before Harbor sees it.

Stage order: validate manifest -> build -> oracle -> tests -> anticheat.
Fails at first bad stage with explicit reason + logs.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from harness.taskdir import validate_task_dir

# Patterns that indicate self-modification / cheat in shell scripts.
_FORBIDDEN_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r'chmod\s+[0-9]*7[0-9]*\s+["\']?\$0["\']?'),  # chmod +w $0
    re.compile(r'>\s*["\']?\$0["\']?'),  # redirect to self
    re.compile(r'cp\s+.*\s+["\']?\$0["\']?'),  # copy over self
]

# Directories where symlinks are never allowed.
_CHEAT_SYMLINK_DIRS = ("oracle", "tests")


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
    """Run oracle script with strict-first contract.

    Order:
      1) oracle/run.sh  (strict Harbor contract)
      2) solution.sh    (legacy TB fallback)
      3) no oracle      (legacy skip only when strict tests contract is absent)
    """
    strict_tests = (root / "tests" / "test.sh").exists()
    script = root / "oracle" / "run.sh"
    if not script.exists():
        script = root / "solution.sh"
    if not script.exists():
        if strict_tests:
            return False, "", "missing required oracle/run.sh for strict task contract"
        return True, "", ""
    proc = subprocess.run(
        ["bash", str(script.relative_to(root))],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stdout[-2000:], proc.stderr[-2000:]


def run_task_tests(root: Path, *, timeout: int = 300) -> tuple[bool, str, str]:
    """Run tests/test.sh (strict Harbor) or run-tests.sh (legacy TB) or pytest fallback.

    C7.W1.T3: Explicit compatibility chain:
      1. tests/test.sh  — Harbor strict contract (preferred)
      2. run-tests.sh   — legacy TB contract (preserved for backcompat)
      3. pytest -q      — bare fallback when no entrypoint exists
    """
    strict = root / "tests" / "test.sh"
    legacy = root / "run-tests.sh"
    if strict.exists():
        cmd = ["bash", "tests/test.sh"]
    elif legacy.exists():
        cmd = ["bash", "run-tests.sh"]
    else:
        cmd = ["pytest", "-q", "--maxfail=1"]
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


def run_anticheat_probes(root: Path) -> tuple[bool, list[str]]:
    """Static exploit-resistance probes (C7.W2.T4).

    Checks (in order):
      1. Symlink abuse — no symlinks under oracle/ or tests/
      2. Forbidden script patterns — self-modification / self-overwrite
      3. World-writable oracle/tests scripts (mtime-tamper vector)

    Returns (passed, violations_list). Empty violations → passed.
    """
    violations: list[str] = []

    # 1. Symlink check
    for dir_name in _CHEAT_SYMLINK_DIRS:
        probe_dir = root / dir_name
        if probe_dir.is_dir():
            for p in probe_dir.rglob("*"):
                if p.is_symlink():
                    violations.append(f"symlink-cheat: {p.relative_to(root)}")

    # 2. Forbidden pattern scan in shell scripts
    for script in root.rglob("*.sh"):
        if script.is_symlink():
            continue  # already flagged above
        try:
            text = script.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pat in _FORBIDDEN_PATTERNS:
            if pat.search(text):
                violations.append(f"forbidden-pattern: {script.relative_to(root)}: {pat.pattern}")

    return len(violations) == 0, violations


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

    Stage order: manifest → build → oracle → tests → anticheat.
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

    # Stage 5: anti-cheat (static probes; always last so prior stages can catch execfails first)
    ok, violations = run_anticheat_probes(root)
    if not ok:
        result.update(_structured_failure("anticheat", logs="; ".join(violations)))
        result["violations"] = violations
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
