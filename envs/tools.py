"""Typed tool call/result ABI for env boundary (C4.W2.T4).

ToolCall + ToolResult: typed, frozen Pydantic models replacing dict-any at env edges.
JSON Schema roundtrip: model_json_schema() → jsonschema-compatible; both directions validate.
Missing/error fields default to empty string (never None); callers must not silent-coerce.
"""

from __future__ import annotations

import json
from typing import Any

from contracts.base import Model


class ToolCall(Model):
    """Typed function-calling tool invocation payload."""

    name: str
    args: dict[str, Any]


class ToolResult(Model):
    """Typed tool execution result; error non-empty on failure."""

    name: str
    output: str = ""
    error: str = ""  # non-empty means tool faulted; callers must surface, not swallow


def tool_call_schema() -> dict[str, Any]:
    """Return JSON Schema for ToolCall (function-calling compatible)."""
    return ToolCall.model_json_schema()


def tool_result_schema() -> dict[str, Any]:
    """Return JSON Schema for ToolResult."""
    return ToolResult.model_json_schema()


def roundtrip_tool_call(payload: dict[str, Any]) -> ToolCall:
    """Validate raw dict → ToolCall; raises ValidationError on bad input."""
    return ToolCall.model_validate(payload)


def roundtrip_tool_result(payload: dict[str, Any]) -> ToolResult:
    """Validate raw dict → ToolResult; raises ValidationError on bad input."""
    return ToolResult.model_validate(payload)


def schema_stable_bytes(schema: dict[str, Any]) -> bytes:
    """Stable canonical JSON bytes for a schema dict (for hash/comparison)."""
    return json.dumps(schema, sort_keys=True).encode()
