"""task check: unified quality-check pipeline for Harbor tasks (C7.W2.T1-5).

Runs: lint (manifest→build→oracle→tests→anticheat) → flake → resource → metadata.
Exit code = failing stage index (0=pass, 1=lint, 2=flake, 3=resource, 4=metadata).
Structured failure payloads for all stages (reuses harness._structured_failure shape).

Usage:
    python -m tools.task_check <task_dir> [--skip-build] [--flake-runs N] [--max-seconds S]
                                          [--max-memory-mb MB]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from harness.task_lint import lint_task, run_oracle, run_task_tests
from harness.taskdir import validate_task_dir

# Stage exit codes (deterministic mapping; mirrors contracts/task_check.py)
_EXIT_PASS = 0
_EXIT_LINT = 1
_EXIT_FLAKE = 2
_EXIT_RESOURCE = 3
_EXIT_METADATA = 4

_SENTINEL_MISSING = -1.0  # wallclock/memory sentinel when measurement unavailable


def _structured_failure(stage: str, **kw: object) -> dict[str, object]:
    """Build structured failure payload mirroring harness shape (C7.W2.T1)."""
    return {"stage": stage, "passed": False, **kw}


# ── Flake detection (C7.W2.T2) ──────────────────────────────────────────────


def _run_flake_check(
    root: Path,
    *,
    n: int = 5,
    timeout: int = 120,
) -> dict[str, object]:
    """Run oracle+tests N times; fail if any run fails or distribution is non-zero variance.

    Returns structured result with pass_count/fail_count/run_summary.
    """
    results: list[dict[str, object]] = []
    for i in range(n):
        ok_oracle, _out_o, err_o = run_oracle(root)
        if not ok_oracle:
            results.append({"run": i, "passed": False, "stage": "oracle", "stderr": err_o})
            continue
        ok_tests, _out_t, err_t = run_task_tests(root, timeout=timeout)
        results.append(
            {
                "run": i,
                "passed": ok_tests,
                "stage": "tests" if not ok_tests else "pass",
                "stderr": err_t if not ok_tests else "",
            }
        )

    pass_count = sum(1 for r in results if r["passed"])
    fail_count = n - pass_count
    summary = {"n": n, "pass_count": pass_count, "fail_count": fail_count, "runs": results}

    if fail_count > 0:
        return _structured_failure(
            "flake",
            pass_count=pass_count,
            fail_count=fail_count,
            run_summary=summary,
            message=f"{fail_count}/{n} runs failed — task is non-deterministic or broken",
        )
    return {
        "stage": "flake",
        "passed": True,
        "pass_count": pass_count,
        "fail_count": 0,
        "run_summary": summary,
    }


# ── Resource gate (C7.W2.T3) ────────────────────────────────────────────────


def _measure_oracle(root: Path, *, timeout: int) -> tuple[dict[str, float], str]:
    """/usr/bin/time -f wrapper; returns ({wallclock_s,memory_mb}, unavailable_reason)."""
    time_bin = Path("/usr/bin/time")
    oracle = root / "oracle" / "run.sh"
    if not time_bin.exists() or not oracle.exists():
        missing = "/usr/bin/time" if not time_bin.exists() else "oracle/run.sh"
        return (
            {"wallclock_s": _SENTINEL_MISSING, "memory_mb": _SENTINEL_MISSING},
            f"missing required dependency: {missing}",
        )

    try:
        proc = subprocess.run(
            [str(time_bin), "-f", "%e %M", "bash", "oracle/run.sh"],
            cwd=str(root),
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout + 5,
        )
        # /usr/bin/time prints to stderr: "<elapsed_s> <max_rss_kb>"
        parts = proc.stderr.strip().split()
        if len(parts) >= 2:
            return (
                {
                    "wallclock_s": float(parts[-2]),
                    "memory_mb": float(parts[-1]) / 1024.0,
                },
                "",
            )
        return (
            {"wallclock_s": _SENTINEL_MISSING, "memory_mb": _SENTINEL_MISSING},
            "unable to parse /usr/bin/time output",
        )
    except subprocess.TimeoutExpired:
        return (
            {"wallclock_s": _SENTINEL_MISSING, "memory_mb": _SENTINEL_MISSING},
            "oracle measurement timeout",
        )
    except (ValueError, OSError) as exc:
        return (
            {"wallclock_s": _SENTINEL_MISSING, "memory_mb": _SENTINEL_MISSING},
            f"oracle measurement failed: {exc}",
        )


def _run_resource_check(
    root: Path,
    *,
    max_seconds: float = 120.0,
    max_memory_mb: float = 512.0,
    strict: bool = True,
) -> dict[str, object]:
    """Enforce wallclock + memory caps.

    strict=True: measurement sentinel (-1.0) is a hard failure (fail-closed).
    strict=False: sentinel is reported but does not fail (legacy compatibility).
    """
    t_start = time.monotonic()
    stats, unavailable_reason = _measure_oracle(root, timeout=int(max_seconds))
    elapsed = time.monotonic() - t_start

    wallclock = stats["wallclock_s"]
    memory = stats["memory_mb"]

    violations: list[str] = []
    if strict and (wallclock == _SENTINEL_MISSING or memory == _SENTINEL_MISSING):
        reason = unavailable_reason or "measurement unavailable"
        violations.append(f"resource stats unavailable in strict mode: {reason}")
    if wallclock != _SENTINEL_MISSING and wallclock > max_seconds:
        violations.append(f"wallclock {wallclock:.1f}s > limit {max_seconds:.1f}s")
    if memory != _SENTINEL_MISSING and memory > max_memory_mb:
        violations.append(f"memory {memory:.1f}MB > limit {max_memory_mb:.1f}MB")
    # If oracle ran but took > max_seconds by monotonic (timeout path)
    if wallclock == _SENTINEL_MISSING and elapsed > max_seconds + 5:
        violations.append(
            f"total elapsed {elapsed:.1f}s exceeds budget (oracle/run.sh missing or timeout)"
        )

    diagnostics: dict[str, object] = {
        "wallclock_s": wallclock,
        "memory_mb": memory,
        "max_seconds": max_seconds,
        "max_memory_mb": max_memory_mb,
        "strict": strict,
    }
    if unavailable_reason:
        diagnostics["unavailable_reason"] = unavailable_reason
    if violations:
        return _structured_failure("resource", violations=violations, diagnostics=diagnostics)
    return {"stage": "resource", "passed": True, "diagnostics": diagnostics}


# ── Metadata validation ──────────────────────────────────────────────────────


def _run_metadata_check(root: Path) -> dict[str, object]:
    """Validate metadata.json against TaskMetadata schema; fail-closed on missing."""
    try:
        from contracts.task_metadata import load_task_metadata

        load_task_metadata(root)
        return {"stage": "metadata", "passed": True}
    except FileNotFoundError as exc:
        return _structured_failure("metadata", message=str(exc))
    except Exception as exc:  # pydantic ValidationError or JSON decode
        return _structured_failure("metadata", message=str(exc))


# ── Orchestrator ─────────────────────────────────────────────────────────────


def check_task(
    root: Path,
    *,
    skip_build: bool = False,
    flake_runs: int = 5,
    max_seconds: float = 120.0,
    max_memory_mb: float = 512.0,
) -> dict[str, object]:
    """Run full quality pipeline; return structured report.

    Exit-code mapping (deterministic):
      0=pass, 1=lint, 2=flake, 3=resource, 4=metadata
    """
    report: dict[str, object] = {
        "root": str(root),
        "passed": False,
        "exit_code": _EXIT_LINT,
        "stages": {},
    }
    stages: dict[str, object] = {}

    # Stage 1: lint (manifest → build → oracle → tests)
    lint_result = lint_task(root, skip_build=skip_build)
    stages["lint"] = lint_result
    if not lint_result["passed"]:
        report["stages"] = stages
        report["exit_code"] = _EXIT_LINT
        return report

    # Stage 2: flake detection
    flake_result = _run_flake_check(root, n=flake_runs, timeout=int(max_seconds))
    stages["flake"] = flake_result
    if not flake_result["passed"]:
        report["stages"] = stages
        report["exit_code"] = _EXIT_FLAKE
        return report

    # Stage 3: resource gate
    strict_mode = validate_task_dir(root).has_strict_tests
    resource_result = _run_resource_check(
        root,
        max_seconds=max_seconds,
        max_memory_mb=max_memory_mb,
        strict=strict_mode,
    )
    stages["resource"] = resource_result
    if not resource_result["passed"]:
        report["stages"] = stages
        report["exit_code"] = _EXIT_RESOURCE
        return report

    # Stage 4: metadata validation
    meta_result = _run_metadata_check(root)
    stages["metadata"] = meta_result
    if not meta_result["passed"]:
        report["stages"] = stages
        report["exit_code"] = _EXIT_METADATA
        return report

    report["passed"] = True
    report["exit_code"] = _EXIT_PASS
    report["stages"] = stages
    return report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="task_check",
        description="Quality-check pipeline for Harbor tasks.",
    )
    p.add_argument("task_dir", help="Task directory to check")
    p.add_argument("--skip-build", action="store_true", help="Skip docker build (for unit tests)")
    p.add_argument(
        "--flake-runs", type=int, default=5, help="Oracle+test reruns for flake check (default 5)"
    )
    p.add_argument("--max-seconds", type=float, default=120.0, help="Wallclock budget in seconds")
    p.add_argument("--max-memory-mb", type=float, default=512.0, help="Memory budget in MB")
    p.add_argument("--out", default=None, help="Write JSON report to this path")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    root = Path(args.task_dir)
    if not root.exists():
        print(f"[task check] ERROR: task dir not found: {root}", file=sys.stderr)
        sys.exit(_EXIT_LINT)

    report = check_task(
        root,
        skip_build=args.skip_build,
        flake_runs=args.flake_runs,
        max_seconds=args.max_seconds,
        max_memory_mb=args.max_memory_mb,
    )
    payload = json.dumps(report, indent=2)
    print(payload)

    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")

    sys.exit(report["exit_code"])


if __name__ == "__main__":
    main()
