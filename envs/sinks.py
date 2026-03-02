"""envs/sinks.py: concrete RolloutSink implementations (C7.W7.T3).

JsonlSink: append-only JSONL file writer registered as rollout_sink="jsonl".
Protocol-backed: no concrete dependency leakage into core protocols.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, cast

from envs.abi import RolloutSink, register_rollout_sink


class JsonlSink:
    """Append-only JSONL file sink for rollout episodes (RolloutSink protocol).

    Thread-safe via asyncio lock; all writes serialized.
    flush() ensures all lines are flushed to disk.
    """

    name: str = "jsonl"

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self._path.open("a", encoding="utf-8")
        self._lock = asyncio.Lock()

    async def emit(self, episode: dict[str, Any]) -> None:
        """Serialize episode dict to JSONL line and append to file (canonical, sorted keys)."""
        line = json.dumps(episode, sort_keys=True, default=str)
        async with self._lock:
            self._fh.write(line + "\n")

    async def flush(self) -> None:
        """Flush buffered writes to disk."""
        async with self._lock:
            self._fh.flush()

    async def close(self) -> None:
        """Close file handle; idempotent."""
        async with self._lock:
            if not self._fh.closed:
                self._fh.close()


# Register on module import (mirror dataset_backend.py pattern)
register_rollout_sink("jsonl", cast("type[RolloutSink]", JsonlSink))
