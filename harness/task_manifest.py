"""Terminal-Bench task directory anatomy: required file constants + manifest model."""

from __future__ import annotations

from contracts.base import Model

REQUIRED: frozenset[str] = frozenset({"Dockerfile", "docker-compose.yaml", "task.yaml", "tests"})
OPTIONAL: frozenset[str] = frozenset({"run-tests.sh", "solution.sh"})


class TaskManifest(Model):
    """Declared anatomy of a Terminal-Bench task directory."""

    required: tuple[str, ...] = tuple(sorted(REQUIRED))
    optional: tuple[str, ...] = tuple(sorted(OPTIONAL))
