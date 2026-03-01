"""Tests: sentinel v2_env_gate hard set (C4.W5.T4)."""

from __future__ import annotations

import json
from pathlib import Path

_SENTINELS_DIR = Path(__file__).parent.parent.parent / "sentinels"
_V2 = _SENTINELS_DIR / "v2_env_gate.jsonl"

_REQUIRED_FIELDS = {"id", "ex_id", "prompt", "answer", "expected_score", "tags", "bucket"}
_VALID_BUCKETS = {"timeout", "tool_failure", "near_miss", "pass"}


def _load() -> list[dict]:
    rows = []
    for line in _V2.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


class TestSentinelFileExists:
    def test_v2_file_present(self) -> None:
        assert _V2.exists(), "sentinels/v2_env_gate.jsonl must exist"

    def test_v2_is_valid_jsonl(self) -> None:
        rows = _load()
        assert len(rows) > 0


class TestSentinelRowShape:
    def test_all_required_fields_present(self) -> None:
        for row in _load():
            missing = _REQUIRED_FIELDS - set(row.keys())
            assert not missing, f"Row {row['id']} missing: {missing}"

    def test_expected_score_in_range(self) -> None:
        for row in _load():
            s = row["expected_score"]
            assert 0.0 <= s <= 1.0, f"Row {row['id']} score {s} out of range"

    def test_ids_unique(self) -> None:
        ids = [r["id"] for r in _load()]
        assert len(ids) == len(set(ids)), "Duplicate IDs in v2 sentinel set"

    def test_ex_ids_unique(self) -> None:
        ex_ids = [r["ex_id"] for r in _load()]
        assert len(ex_ids) == len(set(ex_ids)), "Duplicate ex_ids in v2 sentinel set"

    def test_tags_are_lists(self) -> None:
        for row in _load():
            assert isinstance(row["tags"], list), f"Row {row['id']} tags must be list"

    def test_buckets_valid(self) -> None:
        for row in _load():
            assert row["bucket"] in _VALID_BUCKETS, (
                f"Row {row['id']} bucket '{row['bucket']}' not in {_VALID_BUCKETS}"
            )

    def test_version_field_present(self) -> None:
        for row in _load():
            assert "version" in row, f"Row {row['id']} missing version field"
            assert row["version"] == "2"


class TestSentinelBucketCoverage:
    def test_timeout_bucket_present(self) -> None:
        buckets = {r["bucket"] for r in _load()}
        assert "timeout" in buckets, "v2 must include timeout bucket"

    def test_tool_failure_bucket_present(self) -> None:
        buckets = {r["bucket"] for r in _load()}
        assert "tool_failure" in buckets, "v2 must include tool_failure bucket"

    def test_near_miss_bucket_present(self) -> None:
        buckets = {r["bucket"] for r in _load()}
        assert "near_miss" in buckets, "v2 must include near_miss bucket"

    def test_has_at_least_six_rows(self) -> None:
        assert len(_load()) >= 6, "v2 sentinel hard set must have >= 6 rows"


class TestSentinelCompatibility:
    def test_compatible_with_drift_loader(self) -> None:
        from judge.drift import load_sentinels

        rows = load_sentinels(_V2)
        assert len(rows) > 0

    def test_all_have_expected_score_float(self) -> None:
        for row in _load():
            assert isinstance(row["expected_score"], float | int)
