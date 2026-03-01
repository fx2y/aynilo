"""Run store: write run dirs eagerly before transforms; normalizer crash safe."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any


class RunStore:
    """Manages the runs/<run_id>/ directory tree; writes before transforms."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def new_run_id(self) -> str:
        return uuid.uuid4().hex

    def run_dir(self, run_id: str) -> Path:
        return self.root / run_id

    def write_run_meta(self, run_id: str, meta: dict[str, Any]) -> Path:
        """Create run dir layout + write run.json + touch trace.jsonl; idempotent."""
        d = self.run_dir(run_id)
        d.mkdir(parents=True, exist_ok=True)
        (d / "raw").mkdir(exist_ok=True)
        (d / "artifacts").mkdir(exist_ok=True)
        # C2.W3.T7: touch trace.jsonl at init so it always exists
        trace = d / "trace.jsonl"
        if not trace.exists():
            trace.touch()
        path = d / "run.json"
        path.write_text(json.dumps(meta, indent=2, sort_keys=True))
        return path

    def write_raw_blob(self, run_id: str, name: str, content: str) -> Path:
        """Write a raw Harbor blob into raw/<name>; enforces basename (no traversal)."""
        safe = Path(name).name  # C2.W3.T7: enforce basename; strips any path prefix
        if safe != name or not safe:
            raise ValueError(f"write_raw_blob name must be a plain filename; got {name!r}")
        d = self.run_dir(run_id) / "raw"
        d.mkdir(parents=True, exist_ok=True)
        path = d / safe
        path.write_text(content)
        return path

    def append_trace_row(self, run_id: str, row: dict[str, Any]) -> None:
        """Append one normalized trace row to trace.jsonl (newline-delimited)."""
        path = self.run_dir(run_id) / "trace.jsonl"
        with path.open("a") as fh:
            fh.write(json.dumps(row) + "\n")

    def read_run_meta(self, run_id: str) -> dict[str, Any]:
        path = self.run_dir(run_id) / "run.json"
        data: dict[str, Any] = json.loads(path.read_text())
        return data

    def read_trace_rows(self, run_id: str) -> list[dict[str, Any]]:
        path = self.run_dir(run_id) / "trace.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
