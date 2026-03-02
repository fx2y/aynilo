"""minimize_task: delta-style shrink loop over artifact dirs until failure no longer reproduces (C7.W4.T5).

Usage:
    python -m tools.minimize_task --trace <sha256|path> --ex <ex_id> --artifacts <dir>
                                  [--store <root>] [--max-iters N] [--dry-run]

Oracle predicate: repro CLI (tools.repro); shrinks dir file-by-file (largest first).
Persists shrink trace JSON to <artifacts_dir>/_shrink_trace.json.
Exit code: 0=minimized, 1=already minimal, 2=never failed, 3=error.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

_DEFAULT_STORE_ROOT = Path.home() / ".cache" / "rlft" / "shards"
_SHRINK_TRACE_FILE = "_shrink_trace.json"

# Exit codes (deterministic mapping)
EXIT_MINIMIZED = 0
EXIT_ALREADY_MINIMAL = 1
EXIT_NEVER_FAILED = 2
EXIT_ERROR = 3


# ── Oracle predicate interface ────────────────────────────────────────────────

OracleFn = Callable[[Path], bool]
"""oracle_fn(artifacts_dir) -> True if failure still reproduces, False if fixed/passes."""


def repro_oracle(
    trace: str,
    ex: str,
    store: str,
) -> OracleFn:
    """Build oracle predicate that calls repro CLI with --run-tests.

    Returns True (failure reproduces) when repro exits non-zero.
    Reuses tools.repro as canonical oracle (C7.W6.T1-T5, C7.W4.T5).
    """

    def _check(artifacts_dir: Path) -> bool:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.repro",
                "--trace",
                trace,
                "--ex",
                ex,
                "--store",
                store,
                "--run-tests",
                "--pull-artifacts",
            ],
            capture_output=True,
            text=True,
            cwd=str(artifacts_dir),
        )
        # repro exits non-zero → failure still present → oracle=True
        return result.returncode != 0

    return _check


# ── Minimizer core ────────────────────────────────────────────────────────────


def shrink_artifacts(
    artifacts_dir: Path,
    oracle_fn: OracleFn,
    *,
    max_iters: int = 100,
    dry_run: bool = False,
) -> tuple[list[Path], list[dict[str, Any]]]:
    """Delta-delete loop: remove files one-at-a-time (largest first) while oracle still fails.

    Returns (remaining_files, shrink_trace_steps).
    Deterministic: files sorted by (-size, name) for reproducible ordering.
    Persists shrink trace to <artifacts_dir>/_shrink_trace.json (unless dry_run).
    """
    base = Path(artifacts_dir)
    files = _candidate_files(base)

    # Verify oracle fires before shrinking (fail closed)
    if not oracle_fn(base):
        return list(files), []

    shrink_trace: list[dict[str, Any]] = []
    iteration = 0

    for candidate in files:
        if iteration >= max_iters:
            break
        if not candidate.exists():
            continue
        if candidate.name == _SHRINK_TRACE_FILE:
            continue  # never delete the shrink trace itself

        # Tentative deletion
        backup = _backup_path(candidate, base)
        if not dry_run:
            shutil.move(str(candidate), str(backup))

        still_fails = oracle_fn(base) if not dry_run else True

        step: dict[str, Any] = {
            "iter": iteration,
            "removed": str(candidate.relative_to(base)),
            "oracle_still_fails": still_fails,
            "dry_run": dry_run,
        }

        if still_fails or dry_run:
            # Keep deletion: file not needed for failure reproduction
            if not dry_run and backup.exists():
                backup.unlink()
            shrink_trace.append({**step, "action": "removed"})
        else:
            # Restore: file required to reproduce failure
            if not dry_run and backup.exists():
                shutil.move(str(backup), str(candidate))
            shrink_trace.append({**step, "action": "restored"})

        iteration += 1

    # Cleanup any leftover backups
    if not dry_run:
        for bp in base.glob("*.shrink_bak"):
            bp.unlink(missing_ok=True)

    # Persist shrink trace
    if not dry_run and shrink_trace:
        trace_path = base / _SHRINK_TRACE_FILE
        trace_path.write_text(
            json.dumps({"steps": shrink_trace}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    remaining = _candidate_files(base)
    return list(remaining), shrink_trace


def _candidate_files(base: Path) -> list[Path]:
    """Sorted candidate files: largest first, then by name for determinism."""
    files = [f for f in base.rglob("*") if f.is_file() and f.name != _SHRINK_TRACE_FILE]
    files.sort(key=lambda f: (-f.stat().st_size, str(f)))
    return files


def _backup_path(f: Path, base: Path) -> Path:
    return base / (f.name + ".shrink_bak")


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="minimize_task",
        description="Shrink artifact set to minimal repro using repro CLI as oracle.",
    )
    p.add_argument("--trace", required=True, help="Shard digest or path (passed to repro)")
    p.add_argument("--ex", required=True, help="Example ID")
    p.add_argument(
        "--artifacts",
        required=True,
        help="Artifact directory to shrink (modified in-place)",
    )
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="CAS store root")
    p.add_argument("--max-iters", type=int, default=100, help="Max shrink iterations")
    p.add_argument("--dry-run", action="store_true", help="Simulate shrink; no file mutations")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    artifacts_dir = Path(args.artifacts)
    if not artifacts_dir.exists():
        print(f"ERROR: artifacts dir not found: {artifacts_dir}", file=sys.stderr)
        return EXIT_ERROR

    oracle_fn = repro_oracle(args.trace, args.ex, args.store)

    # Pre-flight: verify failure reproduces before shrinking
    if not oracle_fn(artifacts_dir):
        print(
            "WARNING: oracle did not detect failure in initial run; nothing to minimize.",
            file=sys.stderr,
        )
        return EXIT_NEVER_FAILED

    remaining, steps = shrink_artifacts(
        artifacts_dir,
        oracle_fn,
        max_iters=args.max_iters,
        dry_run=args.dry_run,
    )

    removed = sum(1 for s in steps if s.get("action") == "removed")
    print(f"shrink_iters={len(steps)}")
    print(f"files_removed={removed}")
    print(f"files_remaining={len(remaining)}")

    if removed == 0:
        return EXIT_ALREADY_MINIMAL
    return EXIT_MINIMIZED


if __name__ == "__main__":
    sys.exit(main())
