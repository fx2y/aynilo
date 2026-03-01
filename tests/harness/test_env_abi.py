"""Tests: env ABI protocol seams + ExampleRecord model + factory registry."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from envs.abi import (
    DatasetSource,
    ExampleRecord,
    RolloutSink,
    ToolExecutor,
    get_dataset_source,
    get_rollout_sink,
    get_tool_executor,
    register_dataset_source,
    register_rollout_sink,
    register_tool_executor,
)

# ---------------------------------------------------------------------------
# ExampleRecord
# ---------------------------------------------------------------------------


class TestExampleRecord:
    def test_fields_accessible(self) -> None:
        ex = ExampleRecord(ex_id="abc", prompt="solve x", metadata={"task_id": "t1"})
        assert ex.ex_id == "abc"
        assert ex.prompt == "solve x"
        assert ex.metadata["task_id"] == "t1"

    def test_frozen(self) -> None:
        ex = ExampleRecord(ex_id="x", prompt="p")
        with pytest.raises(ValidationError):
            ex.ex_id = "y"  # type: ignore[misc]

    def test_extra_forbidden(self) -> None:
        with pytest.raises(ValidationError):
            ExampleRecord.model_validate({"ex_id": "x", "prompt": "p", "bogus": True})

    def test_metadata_optional(self) -> None:
        ex = ExampleRecord(ex_id="x", prompt="p")
        assert ex.metadata == {}


# ---------------------------------------------------------------------------
# DatasetSource protocol
# ---------------------------------------------------------------------------


class _ConcreteDS:
    name = "test-ds"

    def __iter__(self):  # type: ignore[override]
        yield ExampleRecord(ex_id="e1", prompt="q1")


class TestDatasetSourceProtocol:
    def test_concrete_satisfies(self) -> None:
        assert isinstance(_ConcreteDS(), DatasetSource)

    def test_object_missing_iter_fails(self) -> None:
        class _Bad:
            name = "x"

        assert not isinstance(_Bad(), DatasetSource)

    def test_object_missing_name_fails(self) -> None:
        class _Bad:
            def __iter__(self):  # type: ignore[override]
                return iter([])

        assert not isinstance(_Bad(), DatasetSource)

    def test_iter_yields_records(self) -> None:
        ds = _ConcreteDS()
        records = list(ds)
        assert len(records) == 1
        assert records[0].ex_id == "e1"


# ---------------------------------------------------------------------------
# ToolExecutor protocol
# ---------------------------------------------------------------------------


class _ConcreteTE:
    name = "test-te"

    async def execute(self, ex_id: str, cmd: list[str], *, env: dict, timeout_s: int) -> tuple:
        return (0, "ok\n", "")

    async def close(self) -> None:
        pass


class TestToolExecutorProtocol:
    def test_concrete_satisfies(self) -> None:
        assert isinstance(_ConcreteTE(), ToolExecutor)

    def test_object_missing_execute_fails(self) -> None:
        class _Bad:
            name = "x"

            async def close(self) -> None:
                pass

        assert not isinstance(_Bad(), ToolExecutor)

    def test_object_missing_close_fails(self) -> None:
        class _Bad:
            name = "x"

            async def execute(self, *a: Any, **kw: Any) -> tuple:
                return (0, "", "")

        assert not isinstance(_Bad(), ToolExecutor)


# ---------------------------------------------------------------------------
# RolloutSink protocol
# ---------------------------------------------------------------------------


class _ConcreteRS:
    name = "test-rs"

    async def emit(self, episode: dict[str, Any]) -> None:
        pass

    async def flush(self) -> None:
        pass


class TestRolloutSinkProtocol:
    def test_concrete_satisfies(self) -> None:
        assert isinstance(_ConcreteRS(), RolloutSink)

    def test_object_missing_emit_fails(self) -> None:
        class _Bad:
            name = "x"

            async def flush(self) -> None:
                pass

        assert not isinstance(_Bad(), RolloutSink)

    def test_object_missing_flush_fails(self) -> None:
        class _Bad:
            name = "x"

            async def emit(self, ep: dict[str, Any]) -> None:
                pass

        assert not isinstance(_Bad(), RolloutSink)


# ---------------------------------------------------------------------------
# Factory registry
# ---------------------------------------------------------------------------


class TestFactoryRegistry:
    def test_register_and_get_dataset_source(self) -> None:
        register_dataset_source("_test_ds", _ConcreteDS)
        src = get_dataset_source("_test_ds")
        assert isinstance(src, DatasetSource)

    def test_register_and_get_tool_executor(self) -> None:
        register_tool_executor("_test_te", _ConcreteTE)
        exe = get_tool_executor("_test_te")
        assert isinstance(exe, ToolExecutor)

    def test_register_and_get_rollout_sink(self) -> None:
        register_rollout_sink("_test_rs", _ConcreteRS)
        sink = get_rollout_sink("_test_rs")
        assert isinstance(sink, RolloutSink)

    def test_unknown_raises_key_error(self) -> None:
        with pytest.raises(KeyError, match="no-such-ds"):
            get_dataset_source("no-such-ds")
        with pytest.raises(KeyError, match="no-such-te"):
            get_tool_executor("no-such-te")
        with pytest.raises(KeyError, match="no-such-rs"):
            get_rollout_sink("no-such-rs")
