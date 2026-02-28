"""Template DatasetAdapter: copy + rename; implement build_tasks().

Steps to create a new adapter:
1. cp -r adapters/_template adapters/<your_bench>
2. Rename TemplateAdapter -> <YourBench>Adapter
3. Implement build_tasks() to generate TB task dirs under out/
4. Verify: python -m adapters.<your_bench>.run_adapter --src /data --out ./tasks
5. Gate: run parity.py to record baseline resolved rate
"""

from __future__ import annotations

from pathlib import Path

from adapters.abi import AdapterOutput, DatasetAdapter


def build_tasks(src: Path, out: Path) -> AdapterOutput:
    """Convert benchmark at src into Terminal-Bench task dirs under out/.

    Each task dir must contain: Dockerfile, docker-compose.yaml, task.yaml, tests/.
    Override this function with benchmark-specific logic.

    Returns:
        AdapterOutput with count and relative paths of written task dirs.
    """
    out.mkdir(parents=True, exist_ok=True)
    # TODO: iterate src, emit one task dir per item
    task_dirs: list[str] = []
    return AdapterOutput(tasks_written=len(task_dirs), task_dirs=task_dirs)


class TemplateAdapter:
    """Concrete DatasetAdapter implementation.  Replace with real logic."""

    def build(self, src: Path, out: Path) -> AdapterOutput:
        return build_tasks(src, out)


# Protocol check at import time: raises AttributeError if shape is wrong.
_: DatasetAdapter = TemplateAdapter()
