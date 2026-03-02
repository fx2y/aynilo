"""Tests: load_environment facade — determinism, composition, single public ABI (C4.W1.T2, C4.K2)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from envs.abi import (
    DatasetSource,
    ExampleRecord,
    RolloutSink,
    ToolExecutor,
    register_dataset_source,
    register_rollout_sink,
    register_tool_executor,
)
from envs.factory import Environment, _args_digest, load_environment

# ---------------------------------------------------------------------------
# Stub implementations for factory resolution
# ---------------------------------------------------------------------------

_STUB_PREFIX = "_test_factory_"


class _StubDS:
    name = _STUB_PREFIX + "ds"

    def __init__(self, **_: Any) -> None:
        pass

    def __iter__(self) -> Iterator[ExampleRecord]:
        yield ExampleRecord(ex_id="e1", prompt="q1")


class _StubTE:
    name = _STUB_PREFIX + "te"

    def __init__(self, **_: Any) -> None:
        pass

    async def execute(
        self, ex_id: str, cmd: list[str], *, env: dict[str, str], timeout_s: int
    ) -> tuple[int, str, str]:
        return 0, "ok", ""

    async def close(self) -> None:
        pass


class _StubRS:
    name = _STUB_PREFIX + "rs"

    def __init__(self, **_: Any) -> None:
        pass

    async def emit(self, episode: dict[str, Any]) -> None:
        pass

    async def flush(self) -> None:
        pass


# Register once per module (idempotent)
register_dataset_source(_StubDS.name, _StubDS)  # type: ignore[arg-type]
register_tool_executor(_StubTE.name, _StubTE)  # type: ignore[arg-type]
register_rollout_sink(_StubRS.name, _StubRS)  # type: ignore[arg-type]

_ENV_ARGS: dict[str, Any] = {
    "dataset_source": _StubDS.name,
    "tool_executor": _StubTE.name,
    "rollout_sink": _StubRS.name,
}


class TestLoadEnvironmentReturnsEnvironment:
    def test_returns_environment_instance(self) -> None:
        env = load_environment(**_ENV_ARGS)
        assert isinstance(env, Environment)

    def test_dataset_source_attached(self) -> None:
        env = load_environment(**_ENV_ARGS)
        assert isinstance(env.dataset_source, DatasetSource)

    def test_tool_executor_attached(self) -> None:
        env = load_environment(**_ENV_ARGS)
        assert isinstance(env.tool_executor, ToolExecutor)

    def test_rollout_sink_attached(self) -> None:
        env = load_environment(**_ENV_ARGS)
        assert isinstance(env.rollout_sink, RolloutSink)

    def test_args_hash_present(self) -> None:
        env = load_environment(**_ENV_ARGS)
        assert env.args_hash
        assert len(env.args_hash) == 16  # sha256[:16]

    def test_unknown_source_raises(self) -> None:
        with pytest.raises(KeyError):
            load_environment(
                dataset_source="nonexistent",
                tool_executor=_StubTE.name,
                rollout_sink=_StubRS.name,
            )

    def test_unknown_kwargs_rejected(self) -> None:
        with pytest.raises(ValueError, match="Unknown load_environment kwargs"):
            load_environment(**_ENV_ARGS, seed=123)


class TestLoadEnvironmentDeterminism:
    def test_same_args_same_hash(self) -> None:
        e1 = load_environment(**_ENV_ARGS)
        e2 = load_environment(**_ENV_ARGS)
        assert e1.args_hash == e2.args_hash

    def test_different_args_different_hash(self) -> None:
        e1 = load_environment(**_ENV_ARGS)
        e2 = load_environment(**{**_ENV_ARGS, "ds_seed": 42})
        assert e1.args_hash != e2.args_hash

    def test_args_digest_stable(self) -> None:
        args = {"a": 1, "b": "x"}
        assert _args_digest(args) == _args_digest(args)


class TestEnvironmentPublicABI:
    def test_load_environment_importable_from_envs(self) -> None:
        """load_environment must be reachable from the package root (C4.K2)."""
        from envs import load_environment as fn

        assert callable(fn)

    def test_environment_importable_from_envs(self) -> None:
        from envs import Environment as Env

        assert Env is Environment

    def test_no_other_public_constructors_in_envs_init(self) -> None:
        """C4.K2: only protocol types + Environment + ExampleRecord in env package root."""
        import envs

        public = [n for n in dir(envs) if not n.startswith("_")]
        constructors = {n for n in public if isinstance(getattr(envs, n), type)}
        # Environment, ExampleRecord, and the protocol ABIs are all acceptable
        allowed = {"Environment", "ExampleRecord", "DatasetSource", "ToolExecutor", "RolloutSink"}
        unexpected = constructors - allowed
        assert not unexpected, f"Unexpected public types: {unexpected}"


# ── C7.W7.T3: JsonlSink registration ─────────────────────────────────────────


class TestJsonlSinkRegistration:
    def test_jsonl_sink_registered(self, tmp_path: Path) -> None:
        """importing envs.sinks registers jsonl sink in factory (C7.W7.T3)."""
        import envs.sinks  # noqa: F401  trigger registration
        from envs.abi import get_rollout_sink

        sink = get_rollout_sink("jsonl", path=str(tmp_path / "out.jsonl"))
        assert sink is not None

    def test_jsonl_sink_name(self, tmp_path: Path) -> None:
        import envs.sinks  # noqa: F401
        from envs.abi import get_rollout_sink

        sink = get_rollout_sink("jsonl", path=str(tmp_path / "out.jsonl"))
        assert sink.name == "jsonl"

    def test_jsonl_sink_is_rollout_sink(self, tmp_path: Path) -> None:
        import envs.sinks  # noqa: F401
        from envs.abi import RolloutSink, get_rollout_sink

        sink = get_rollout_sink("jsonl", path=str(tmp_path / "out.jsonl"))
        assert isinstance(sink, RolloutSink)

    def test_jsonl_sink_emit_writes_line(self, tmp_path: Path) -> None:
        import asyncio
        import json

        import envs.sinks  # noqa: F401
        from envs.abi import get_rollout_sink

        out = tmp_path / "out.jsonl"
        sink = get_rollout_sink("jsonl", path=str(out))

        async def _run() -> None:
            await sink.emit({"episode_id": "ep1", "ex_id": "x", "steps": [], "final_reward": 1.0})
            await sink.flush()

        asyncio.run(_run())
        assert out.exists()
        lines = [ln for ln in out.read_text().splitlines() if ln.strip()]
        assert len(lines) == 1
        record = json.loads(lines[0])
        assert record["ex_id"] == "x"

    def test_jsonl_sink_load_environment_integration(self, tmp_path: Path) -> None:
        """load_environment resolves jsonl sink via prefixed kwargs path (C7.W7.T3)."""
        import envs.sinks  # noqa: F401
        from envs.abi import RolloutSink
        from envs.factory import load_environment

        env = load_environment(
            dataset_source=_StubDS.name,
            tool_executor=_StubTE.name,
            rollout_sink="jsonl",
            rs_path=str(tmp_path / "sink.jsonl"),
        )
        assert isinstance(env.rollout_sink, RolloutSink)
