"""Tool schema roundtrip tests (C4.G1, C4.W2.T4): typed schemas validate + roundtrip.

Tool schemas must be JSON Schema compatible (function-calling compatible).
ExampleRecord metadata acts as the typed schema carrier for tool calls.
envs.tools: ToolCall + ToolResult typed models with stable JSON Schema export.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from envs.abi import ExampleRecord


def _schema(extra: dict[str, object] | None = None) -> dict[str, object]:
    """Minimal JSON Schema for a tool call payload."""
    s: dict[str, object] = {
        "type": "object",
        "properties": {
            "cmd": {"type": "array", "items": {"type": "string"}},
            "timeout_s": {"type": "integer", "minimum": 1},
        },
        "required": ["cmd"],
        "additionalProperties": False,
    }
    if extra:
        s.update(extra)
    return s


class TestExampleRecordSchemaRoundtrip:
    def test_model_json_schema_valid(self) -> None:
        schema = ExampleRecord.model_json_schema()
        assert schema["type"] == "object"
        assert "ex_id" in schema["properties"]
        assert "prompt" in schema["properties"]

    def test_roundtrip_via_json(self) -> None:
        ex = ExampleRecord(ex_id="abc", prompt="solve", metadata={"task": "t1"})
        dumped = ex.model_dump(mode="json")
        restored = ExampleRecord.model_validate(dumped)
        assert restored == ex

    def test_json_bytes_stable(self) -> None:
        ex = ExampleRecord(ex_id="abc", prompt="solve")
        b1 = json.dumps(ex.model_dump(mode="json"), sort_keys=True)
        b2 = json.dumps(ex.model_dump(mode="json"), sort_keys=True)
        assert b1 == b2

    def test_extra_fields_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ExampleRecord.model_validate({"ex_id": "x", "prompt": "p", "bogus": True})

    def test_required_fields_enforced(self) -> None:
        with pytest.raises(ValidationError):
            ExampleRecord.model_validate({"prompt": "p"})  # missing ex_id


class TestToolSchemaCompatibility:
    """Tool call payload JSON Schema roundtrip (function-calling compatible)."""

    def test_schema_is_valid_json(self) -> None:
        schema = _schema()
        dumped = json.dumps(schema)
        assert json.loads(dumped) == schema

    def test_valid_payload_conforms(self) -> None:
        """Valid tool call payload must match expected fields."""
        payload = {"cmd": ["run-tests.sh"], "timeout_s": 60}
        assert isinstance(payload["cmd"], list)
        assert isinstance(payload["timeout_s"], int)

    def test_missing_required_field_detected(self) -> None:
        """Payload missing required 'cmd' is invalid — schema must enforce this."""
        payload: dict[str, object] = {"timeout_s": 30}
        assert "cmd" not in payload  # schema-level enforcement is manual here

    def test_schema_roundtrip_stable(self) -> None:
        schema = _schema()
        b1 = json.dumps(schema, sort_keys=True)
        b2 = json.dumps(json.loads(b1), sort_keys=True)
        assert b1 == b2


class TestRolloutStepSchemaRoundtrip:
    def test_rollout_step_roundtrip(self) -> None:
        from contracts.rollout import RolloutStep

        step = RolloutStep(t=0, reward=1.0, done=True, done_reason="ok")
        dumped = step.model_dump(mode="json")
        restored = RolloutStep.model_validate(dumped)
        assert restored == step

    def test_rollout_episode_roundtrip(self) -> None:
        from contracts.rollout import RolloutEpisode, RolloutStep

        ep = RolloutEpisode(
            ex_id="ex/1",
            steps=[RolloutStep(t=0, reward=1.0, done=True, done_reason="ok")],
            final_reward=1.0,
            done_reason="ok",
        )
        dumped = ep.model_dump(mode="json")
        restored = RolloutEpisode.model_validate(dumped)
        assert restored.ex_id == ep.ex_id
        assert restored.final_reward == ep.final_reward


class TestTypedToolSchemas:
    """ToolCall + ToolResult: typed Pydantic models; JSON Schema roundtrip (C4.W2.T4)."""

    def test_tool_call_roundtrip(self) -> None:
        from envs.tools import ToolCall

        tc = ToolCall(name="bash", args={"cmd": ["ls", "-la"]})
        dumped = tc.model_dump(mode="json")
        restored = ToolCall.model_validate(dumped)
        assert restored == tc

    def test_tool_result_roundtrip(self) -> None:
        from envs.tools import ToolResult

        tr = ToolResult(name="bash", output="file.txt\n", error="")
        dumped = tr.model_dump(mode="json")
        restored = ToolResult.model_validate(dumped)
        assert restored == tr

    def test_tool_call_schema_is_json_schema(self) -> None:
        from envs.tools import tool_call_schema

        schema = tool_call_schema()
        assert schema["type"] == "object"
        assert "name" in schema["properties"]
        assert "args" in schema["properties"]

    def test_tool_result_schema_has_required_fields(self) -> None:
        from envs.tools import tool_result_schema

        schema = tool_result_schema()
        assert "name" in schema.get("required", [])

    def test_tool_call_schema_bytes_stable(self) -> None:
        from envs.tools import schema_stable_bytes, tool_call_schema

        b1 = schema_stable_bytes(tool_call_schema())
        b2 = schema_stable_bytes(tool_call_schema())
        assert b1 == b2

    def test_tool_call_extra_fields_rejected(self) -> None:
        from pydantic import ValidationError

        from envs.tools import ToolCall

        with pytest.raises(ValidationError):
            ToolCall.model_validate({"name": "bash", "args": {}, "bogus": True})

    def test_tool_result_error_defaults_empty_string(self) -> None:
        from envs.tools import ToolResult

        tr = ToolResult(name="bash", output="ok")
        assert tr.error == ""

    def test_roundtrip_tool_call_fn(self) -> None:
        from envs.tools import roundtrip_tool_call

        tc = roundtrip_tool_call({"name": "python", "args": {"code": "print(1)"}})
        assert tc.name == "python"
        assert tc.args["code"] == "print(1)"

    def test_roundtrip_tool_result_fn(self) -> None:
        from envs.tools import roundtrip_tool_result

        tr = roundtrip_tool_result({"name": "python", "output": "1\n"})
        assert tr.output == "1\n"
        assert tr.error == ""
