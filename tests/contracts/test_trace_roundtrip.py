"""Trace roundtrip and hash stability tests."""

from __future__ import annotations

import json
from pathlib import Path

from contracts.ids import cid_body
from contracts.trace import TraceSpec

EXAMPLES_DIR = Path(__file__).parent.parent.parent / "examples"


def test_trace_roundtrip_stable() -> None:
    """encode -> decode -> encode must produce identical JSON bytes."""
    raw = (EXAMPLES_DIR / "trace.json").read_text()
    parsed = TraceSpec.model_validate_json(raw)
    # re-encode using model_dump then sort-key JSON
    re_encoded = json.dumps(parsed.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
    assert re_encoded == raw


def test_trace_hash_stable() -> None:
    """trace_id must be deterministic on same data."""
    raw = (EXAMPLES_DIR / "trace.json").read_text()
    data = json.loads(raw)
    trace_id_from_file = data["trace_id"]
    # recompute
    recomputed = cid_body(data, "trace_id", "schema_version")
    assert trace_id_from_file == recomputed
