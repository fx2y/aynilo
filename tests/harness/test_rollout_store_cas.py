"""Tests: CAS shard store roundtrip + manifest (C4.W4.T2)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from envs.rollout_store import RolloutStore

_EPISODES: list[dict[str, Any]] = [
    {"episode_id": "ep1", "ex_id": "ex/001", "steps": [], "final_reward": 0.0},
    {"episode_id": "ep2", "ex_id": "ex/002", "steps": [], "final_reward": 1.0},
]


class TestRolloutStoreRoundtrip:
    def test_write_returns_sha256(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        digest = store.write_shard(_EPISODES)
        assert len(digest) == 64
        assert all(c in "0123456789abcdef" for c in digest)

    def test_roundtrip_exact_bytes(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        digest = store.write_shard(_EPISODES)
        recovered = store.read_shard(digest)
        assert recovered == _EPISODES

    def test_idempotent_write(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES)
        d2 = store.write_shard(_EPISODES)
        assert d1 == d2

    def test_contains_after_write(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        digest = store.write_shard(_EPISODES)
        assert store.contains_shard(digest)

    def test_missing_shard_returns_false(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        assert not store.contains_shard("a" * 64)

    def test_missing_shard_raises(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        with pytest.raises(FileNotFoundError):
            store.read_shard("b" * 64)

    def test_different_content_different_digest(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES)
        d2 = store.write_shard([{"episode_id": "ep3", "ex_id": "ex/003"}])
        assert d1 != d2

    def test_digest_matches_sha256_of_content(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        episodes: list[dict[str, Any]] = [{"episode_id": "x", "ex_id": "y"}]
        digest = store.write_shard(episodes)
        content = "\n".join(json.dumps(ep, sort_keys=True, default=str) for ep in episodes).encode()
        expected = hashlib.sha256(content).hexdigest()
        assert digest == expected

    def test_empty_shard_roundtrip(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        digest = store.write_shard([])
        assert store.read_shard(digest) == []


class TestRolloutStoreManifest:
    def test_build_manifest_structure(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES)
        manifest = store.build_manifest(
            cfg_sha="cfg123", dataset_sha="ds456", env_sha="env789", shards=[d1]
        )
        assert {"cfg_sha", "dataset_sha", "env_sha", "shards", "format", "version"}.issubset(
            manifest.keys()
        )
        assert manifest["shards"] == [d1]

    def test_manifest_write_read_roundtrip(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES)
        manifest = store.build_manifest(cfg_sha="c", dataset_sha="d", env_sha="e", shards=[d1])
        md = store.write_manifest(manifest)
        recovered = store.read_manifest(md)
        assert recovered == manifest

    def test_manifest_references_shard_digests_only(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES[:1])
        d2 = store.write_shard(_EPISODES[1:])
        manifest = store.build_manifest(cfg_sha="c", dataset_sha="d", env_sha="e", shards=[d1, d2])
        # Shards list contains only hex digests, not episode data
        for shard_ref in manifest["shards"]:
            assert len(shard_ref) == 64

    def test_manifest_idempotent(self, tmp_path: Path) -> None:
        store = RolloutStore(tmp_path)
        d1 = store.write_shard(_EPISODES)
        m = store.build_manifest(cfg_sha="c", dataset_sha="d", env_sha="e", shards=[d1])
        md1 = store.write_manifest(m)
        md2 = store.write_manifest(m)
        assert md1 == md2
