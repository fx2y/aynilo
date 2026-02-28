"""Canonical JSON serialization and content-addressed IDs (blake3)."""

from __future__ import annotations

import json
from typing import Any

from blake3 import blake3


class _Encoder(json.JSONEncoder):
    """Handles Pydantic models, enums, and dataclasses in canonical output."""

    def default(self, o: Any) -> Any:
        if hasattr(o, "model_dump"):
            return o.model_dump(mode="json")
        if hasattr(o, "value"):  # Enum
            return o.value
        return super().default(o)


def canonical_json(v: Any) -> bytes:
    """Stable, minified, sorted-key JSON; rejects NaN/Inf."""
    return json.dumps(
        v, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False, cls=_Encoder
    ).encode()


def cid_body(data: dict[str, Any], *id_keys: str) -> str:
    """Hash body dict excluding identity keys; returns blake3 hex."""
    body = {k: v for k, v in data.items() if k not in id_keys}
    return blake3(canonical_json(body)).hexdigest()


def ensure_cid(data: dict[str, Any], id_key: str, *exclude: str) -> str:
    """Return computed CID, validating any caller-supplied value first."""
    expected = cid_body(data, id_key, *exclude)
    actual = data.get(id_key)
    if actual in ("", None):
        return expected
    if actual != expected:
        raise ValueError(f"id mismatch: got {actual!r}, expected {expected!r}")
    return str(actual)


def validate_cid(data: dict[str, Any], id_key: str, *exclude: str) -> None:
    """Raise ValueError if caller-supplied id_key doesn't match computed hash."""
    ensure_cid(data, id_key, *exclude)
