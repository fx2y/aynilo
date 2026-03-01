"""Env ABI: runtime_checkable protocol seams for dataset source, tool executor, rollout sink.

Mirror of runtime/abi.py SandboxProvider + adapters/abi.py DatasetAdapter patterns.
Concrete SDK imports must never appear in this file.
Factory registry: get_dataset_source / get_tool_executor / get_rollout_sink.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Protocol, runtime_checkable

from pydantic import Field

from contracts.base import Model


class ExampleRecord(Model):
    """Single training/eval example with stable ex_id and prompt payload."""

    ex_id: str  # deterministic content-addressed ID
    prompt: str  # user-visible problem statement
    metadata: dict[str, Any] = Field(default_factory=dict)  # task_id, image_ref, seed, etc.


@runtime_checkable
class DatasetSource(Protocol):
    """Yields deterministic ExampleRecords from a TaskSet expansion."""

    name: str

    def __iter__(self) -> Iterator[ExampleRecord]:
        """Yield examples in stable, deterministic order."""
        ...


@runtime_checkable
class ToolExecutor(Protocol):
    """Executes tool calls directly in a sandbox; no Harbor binary required."""

    name: str

    async def execute(
        self,
        ex_id: str,
        cmd: list[str],
        *,
        env: dict[str, str],
        timeout_s: int,
    ) -> tuple[int, str, str]:
        """Run cmd in sandbox; return (exit_code, stdout, stderr)."""
        ...

    async def close(self) -> None:
        """Release sandbox resources."""
        ...


@runtime_checkable
class RolloutSink(Protocol):
    """Accepts completed rollout episodes for storage or streaming."""

    name: str

    async def emit(self, episode: dict[str, Any]) -> None:
        """Persist one episode dict (must include ex_id field)."""
        ...

    async def flush(self) -> None:
        """Ensure all buffered episodes are written."""
        ...


# ---------------------------------------------------------------------------
# Factory registries — mirror runtime/provider_factory.py pattern
# ---------------------------------------------------------------------------

_DS_REGISTRY: dict[str, Any] = {}
_TE_REGISTRY: dict[str, Any] = {}
_RS_REGISTRY: dict[str, Any] = {}


def register_dataset_source(name: str, cls: type[DatasetSource]) -> None:
    """Register a DatasetSource implementation (called by concrete modules)."""
    _DS_REGISTRY[name] = cls


def register_tool_executor(name: str, cls: type[ToolExecutor]) -> None:
    _TE_REGISTRY[name] = cls


def register_rollout_sink(name: str, cls: type[RolloutSink]) -> None:
    _RS_REGISTRY[name] = cls


def get_dataset_source(name: str, **kwargs: Any) -> DatasetSource:
    cls = _DS_REGISTRY.get(name)
    if cls is None:
        raise KeyError(f"No DatasetSource registered for {name!r}. Available: {list(_DS_REGISTRY)}")
    src: DatasetSource = cls(**kwargs)
    return src


def get_tool_executor(name: str, **kwargs: Any) -> ToolExecutor:
    cls = _TE_REGISTRY.get(name)
    if cls is None:
        raise KeyError(f"No ToolExecutor registered for {name!r}. Available: {list(_TE_REGISTRY)}")
    exe: ToolExecutor = cls(**kwargs)
    return exe


def get_rollout_sink(name: str, **kwargs: Any) -> RolloutSink:
    cls = _RS_REGISTRY.get(name)
    if cls is None:
        raise KeyError(f"No RolloutSink registered for {name!r}. Available: {list(_RS_REGISTRY)}")
    sink: RolloutSink = cls(**kwargs)
    return sink
