"""Schema golden snapshot tests: block accidental drift."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from contracts.registry import TOP_LEVEL_SCHEMAS

SCHEMAS_DIR = Path(__file__).parent.parent.parent / "schemas"


@pytest.mark.parametrize("cls", TOP_LEVEL_SCHEMAS, ids=lambda c: c.__name__)
def test_schema_snapshot(cls: type) -> None:
    got = json.dumps(cls.model_json_schema(), indent=2, sort_keys=True) + "\n"  # type: ignore[attr-defined]
    golden_path = SCHEMAS_DIR / f"{cls.__name__}.json"
    assert golden_path.exists(), f"Missing golden: {golden_path} — run `make gen`"
    assert got == golden_path.read_text(), (
        f"Schema drift for {cls.__name__} — run `make gen` and commit."
    )
