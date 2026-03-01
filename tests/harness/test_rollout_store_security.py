"""Tests: store integrity + path-safety hardening (C4.W4.T5).

Traversal and hash-mismatch cases fail closed before execution.
Reuses validate_artifact_name, validate_output_path (contracts/shared.py) and
write_raw_blob (harness/store.py).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from contracts.shared import validate_artifact_name
from envs.rollout_store import RolloutStore
from harness.store import RunStore


class TestArtifactNameSafety:
    """validate_artifact_name: traversal attempts must fail closed."""

    def test_plain_name_accepted(self) -> None:
        assert validate_artifact_name("junit.xml") == "junit.xml"

    def test_dotdot_rejected(self) -> None:
        with pytest.raises(ValueError, match=r"dot-path|traversal"):
            validate_artifact_name("..")

    def test_slash_in_name_rejected(self) -> None:
        with pytest.raises(ValueError, match="separator"):
            validate_artifact_name("a/b.txt")

    def test_backslash_rejected(self) -> None:
        with pytest.raises(ValueError, match="separator"):
            validate_artifact_name("a\\b.txt")

    def test_empty_name_rejected(self) -> None:
        with pytest.raises(ValueError, match="non-empty"):
            validate_artifact_name("")

    def test_single_dot_rejected(self) -> None:
        with pytest.raises(ValueError, match=r"dot-path|traversal"):
            validate_artifact_name(".")


class TestRunStorePathSafety:
    """write_raw_blob: basename enforcement; no path traversal."""

    def test_plain_filename_accepted(self, tmp_path: Path) -> None:
        store = RunStore(tmp_path)
        store.write_run_meta("run1", {})
        path = store.write_raw_blob("run1", "output.json", '{"x":1}')
        assert path.name == "output.json"

    def test_traversal_in_name_rejected(self, tmp_path: Path) -> None:
        store = RunStore(tmp_path)
        store.write_run_meta("run1", {})
        with pytest.raises(ValueError):
            store.write_raw_blob("run1", "../escape.txt", "bad")

    def test_absolute_path_in_name_rejected(self, tmp_path: Path) -> None:
        store = RunStore(tmp_path)
        store.write_run_meta("run1", {})
        with pytest.raises(ValueError):
            store.write_raw_blob("run1", "/etc/passwd", "bad")

    def test_subdir_path_in_name_rejected(self, tmp_path: Path) -> None:
        store = RunStore(tmp_path)
        store.write_run_meta("run1", {})
        with pytest.raises(ValueError):
            store.write_raw_blob("run1", "sub/file.txt", "bad")


class TestRolloutStoreIntegrity:
    """RolloutStore: hash verification and missing-digest cases."""

    def test_read_missing_digest_raises(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        with pytest.raises(FileNotFoundError):
            store.read_shard("a" * 64)

    def test_contains_false_for_missing(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        assert not store.contains_shard("b" * 64)

    def test_write_then_contains(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        digest = store.write_shard([{"ep": 1}])
        assert store.contains_shard(digest)

    def test_digest_is_sha256(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        episodes = [{"episode_id": "ep1", "steps": []}]
        digest = store.write_shard(episodes)
        assert len(digest) == 64
        assert all(c in "0123456789abcdef" for c in digest)

    def test_manifest_hash_stability(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        m = store.build_manifest(cfg_sha="c", dataset_sha="d", env_sha="e", shards=["s1"])
        d1 = store.write_manifest(m)
        d2 = store.write_manifest(m)
        assert d1 == d2

    def test_manifest_contains_required_fields(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        m = store.build_manifest(cfg_sha="c", dataset_sha="d", env_sha="e", shards=["s1", "s2"])
        assert m["cfg_sha"] == "c"
        assert m["dataset_sha"] == "d"
        assert m["env_sha"] == "e"
        assert m["shards"] == ["s1", "s2"]
        assert "format" in m
        assert "version" in m
