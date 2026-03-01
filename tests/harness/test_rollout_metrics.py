"""Tests: cost/latency instrumentation in Step and TraceSpec (C4.W3.T3)."""

from __future__ import annotations

from contracts.trace import Step
from runtime.trace_builder import TraceBuilder


class TestStepCostLatencyFields:
    def test_default_tokens_in_zero(self) -> None:
        s = Step(t=0.0, state_hash="x", action={})
        assert s.tokens_in == 0.0

    def test_default_tokens_out_zero(self) -> None:
        s = Step(t=0.0, state_hash="x", action={})
        assert s.tokens_out == 0.0

    def test_default_latency_s_zero(self) -> None:
        s = Step(t=0.0, state_hash="x", action={})
        assert s.latency_s == 0.0

    def test_explicit_cost_fields(self) -> None:
        s = Step(t=0.0, state_hash="x", action={}, tokens_in=100.0, tokens_out=50.0, latency_s=1.5)
        assert s.tokens_in == 100.0
        assert s.tokens_out == 50.0
        assert s.latency_s == 1.5

    def test_step_json_includes_cost_fields(self) -> None:
        s = Step(t=0.0, state_hash="x", action={}, tokens_in=10.0)
        d = s.model_dump(mode="json")
        assert "tokens_in" in d
        assert "tokens_out" in d
        assert "latency_s" in d

    def test_no_null_surprise_paths(self) -> None:
        s = Step(t=0.0, state_hash="x", action={})
        d = s.model_dump(mode="json")
        for key in ("tokens_in", "tokens_out", "latency_s"):
            assert d[key] is not None


class TestTraceBuilderCostKwargs:
    def test_append_step_with_cost(self) -> None:
        tb = TraceBuilder(run_id="r1", provider="local")
        tb.append_step(
            state_hash="s0",
            action={"cmd": "ls"},
            tokens_in=100.0,
            tokens_out=50.0,
            latency_s=0.5,
        )
        trace = tb.build()
        step = trace.steps[0]
        assert step.tokens_in == 100.0
        assert step.tokens_out == 50.0
        assert step.latency_s == 0.5

    def test_append_step_defaults_zero_cost(self) -> None:
        tb = TraceBuilder(run_id="r1", provider="local")
        tb.append_step(state_hash="s0", action={})
        step = tb.build().steps[0]
        assert step.tokens_in == 0.0
        assert step.tokens_out == 0.0
        assert step.latency_s == 0.0

    def test_multiple_steps_independent_cost(self) -> None:
        tb = TraceBuilder(run_id="r1", provider="local")
        tb.append_step(state_hash="s0", action={}, tokens_in=10.0)
        tb.append_step(state_hash="s1", action={}, tokens_in=20.0)
        steps = tb.build().steps
        assert steps[0].tokens_in == 10.0
        assert steps[1].tokens_in == 20.0

    def test_trace_spec_cid_stable_with_cost(self) -> None:
        tb = TraceBuilder(run_id="r1", provider="local")
        tb.append_step(state_hash="s0", action={}, tokens_in=5.0, latency_s=0.1)
        t1 = tb.build()
        t2 = tb.build()
        assert t1.trace_id == t2.trace_id
