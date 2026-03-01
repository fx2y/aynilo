"""Tests: shard format freeze — jsonl only, parquet rejected (C4.W4.T1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from envs.rollout_store import (
    SHARD_FORMAT,
    SHARD_VERSION,
    RolloutStore,
    UnsupportedFormatError,
    assert_supported_format,
)


class TestFormatConstants:
    def test_format_is_jsonl(self) -> None:
        assert SHARD_FORMAT == "jsonl"

    def test_version_is_string(self) -> None:
        assert isinstance(SHARD_VERSION, str)
        assert SHARD_VERSION == "1"


class TestAssertSupportedFormat:
    def test_jsonl_accepted(self) -> None:
        assert_supported_format(Path("rollouts.jsonl"))  # no raise

    def test_jsonl_zst_accepted(self) -> None:
        assert_supported_format(Path("rollouts.jsonl.zst"))  # no raise

    def test_parquet_rejected(self) -> None:
        with pytest.raises(UnsupportedFormatError, match="parquet"):
            assert_supported_format(Path("rollouts.parquet"))

    def test_parq_rejected(self) -> None:
        with pytest.raises(UnsupportedFormatError):
            assert_supported_format(Path("rollouts.parq"))

    def test_arrow_rejected(self) -> None:
        with pytest.raises(UnsupportedFormatError):
            assert_supported_format(Path("rollouts.arrow"))

    def test_parquet_in_name_rejected(self) -> None:
        with pytest.raises(UnsupportedFormatError):
            assert_supported_format(Path("rollouts.parquet.zst"))

    def test_unsupported_is_value_error(self) -> None:
        with pytest.raises(ValueError):
            assert_supported_format(Path("rollouts.parquet"))

    def test_txt_not_rejected(self) -> None:
        # txt is not parquet; no raise
        assert_supported_format(Path("rollouts.txt"))

    def test_case_insensitive(self) -> None:
        with pytest.raises(UnsupportedFormatError):
            assert_supported_format(Path("data.PARQUET"))


class TestManifestHasFormatVersion:
    def test_manifest_has_format(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        m = store.build_manifest(cfg_sha="a", dataset_sha="b", env_sha="c", shards=[])
        assert m["format"] == "jsonl"

    def test_manifest_has_version(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        m = store.build_manifest(cfg_sha="a", dataset_sha="b", env_sha="c", shards=[])
        assert m["version"] == "1"

    def test_manifest_roundtrip_preserves_format(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        m = store.build_manifest(cfg_sha="a", dataset_sha="b", env_sha="c", shards=["sha1"])
        digest = store.write_manifest(m)
        loaded = store.read_manifest(digest)
        assert loaded["format"] == "jsonl"
        assert loaded["version"] == "1"
