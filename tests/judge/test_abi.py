"""Tests: judge/abi.py - JudgeAdapter Protocol + StubJudgeAdapter + factory."""

from __future__ import annotations

import pytest

from contracts.judge import LLMJudgeConfig
from judge.abi import JudgeAdapter, StubJudgeAdapter, get_judge_adapter, register_judge_adapter

_CFG = LLMJudgeConfig(model="gpt-4.1-mini", rubric_id="rubric/v1")


class TestJudgeAdapterProtocol:
    def test_stub_is_instance(self) -> None:
        assert isinstance(StubJudgeAdapter(), JudgeAdapter)

    def test_stub_has_name(self) -> None:
        assert StubJudgeAdapter().name == "stub"

    def test_protocol_runtime_checkable(self) -> None:
        # isinstance check must not raise TypeError
        stub = StubJudgeAdapter()
        assert isinstance(stub, JudgeAdapter)


class TestStubJudgeAdapter:
    def test_evaluate_returns_json(self) -> None:
        import asyncio

        stub = StubJudgeAdapter()
        raw = asyncio.run(stub.evaluate("test prompt", cfg=_CFG))
        assert "score" in raw

    def test_custom_response(self) -> None:
        import asyncio

        stub = StubJudgeAdapter(
            response='{"score":0.0,"rationale_short":"fail","evidence":[],"tags":[]}'
        )
        raw = asyncio.run(stub.evaluate("x", cfg=_CFG))
        import json

        assert json.loads(raw)["score"] == 0.0


class TestGetJudgeAdapter:
    def test_stub_factory(self) -> None:
        adapter = get_judge_adapter("stub")
        assert adapter.name == "stub"

    def test_unknown_raises(self) -> None:
        with pytest.raises(KeyError):
            get_judge_adapter("nonexistent_vendor_xyz")

    def test_register_and_retrieve(self) -> None:
        class _MyAdapter:
            name = "my_test_adapter"

            async def evaluate(self, prompt: str, *, cfg: LLMJudgeConfig) -> str:
                return '{"score":1.0}'

        register_judge_adapter("my_test_adapter", _MyAdapter)  # type: ignore[arg-type]
        adapter = get_judge_adapter("my_test_adapter")
        assert adapter.name == "my_test_adapter"
