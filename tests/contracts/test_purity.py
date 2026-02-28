"""Contracts purity guard: contracts must not import runtime deps."""

from __future__ import annotations

import importlib
import sys

# Only block non-stdlib heavy runtime deps; subprocess is stdlib used by pydantic internally.
_FORBIDDEN = {"modal", "docker"}


def test_contracts_pure() -> None:
    """Importing contracts must not pull in modal/docker."""
    to_remove = [k for k in sys.modules if k.startswith("contracts")]
    for k in to_remove:
        del sys.modules[k]

    importlib.import_module("contracts")

    imported = set(sys.modules.keys())
    for forbidden in _FORBIDDEN:
        assert not any(m == forbidden or m.startswith(forbidden + ".") for m in imported), (
            f"contracts import pulled in forbidden module: {forbidden!r}"
        )
