"""Task directory validator: check TB task anatomy without invoking Harbor or Docker."""

from __future__ import annotations

from pathlib import Path

from contracts.base import Model
from harness.task_manifest import REQUIRED


class TaskDir(Model):
    """Result of validating a Terminal-Bench task directory."""

    root: str  # str to stay JSON-serializable
    missing: tuple[str, ...]
    valid: bool
    has_solution: bool
    has_run_tests: bool
    has_strict_tests: bool  # C7.W1.T3: True when tests/test.sh exists (Harbor strict contract)


def validate_task_dir(root: Path) -> TaskDir:
    """Check required files; return TaskDir with missing list and valid flag."""
    missing = tuple(sorted(name for name in REQUIRED if not (root / name).exists()))
    return TaskDir(
        root=str(root),
        missing=missing,
        valid=not missing,
        has_solution=(root / "solution.sh").exists(),
        has_run_tests=(root / "run-tests.sh").exists(),
        has_strict_tests=(root / "tests" / "test.sh").exists(),
    )
