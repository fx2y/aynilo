"""Trace diff: strip known non-determinism, diff the rest."""

from __future__ import annotations

from typing import Any

# Keys that are intentionally non-deterministic and must be stripped before diff.
_NOISE_KEYS: frozenset[str] = frozenset({"trace_id", "meta"})
# Timing keys normalized to 0 to eliminate wall-clock noise.
_TIME_KEYS: frozenset[str] = frozenset({"t"})


def _strip_noise(row: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in row.items() if k not in _NOISE_KEYS}
    for k in _TIME_KEYS:
        if k in out:
            out[k] = 0
    return out


def diff_trace_rows(
    a: list[dict[str, Any]],
    b: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compare two normalized trace row sequences; return differing entries only.

    Strips trace_id, meta, and normalizes t=0 before comparison.
    Returns [] if semantically identical.
    """
    a_clean = [_strip_noise(r) for r in a]
    b_clean = [_strip_noise(r) for r in b]
    diffs: list[dict[str, Any]] = []
    for i, (ra, rb) in enumerate(zip(a_clean, b_clean, strict=False)):
        if ra != rb:
            diffs.append({"step": i, "a": ra, "b": rb})
    if len(a_clean) != len(b_clean):
        diffs.append({"length_mismatch": {"a": len(a_clean), "b": len(b_clean)}})
    return diffs
