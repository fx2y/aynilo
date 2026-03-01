"""RolloutStore: CAS shard store for rollout episodes (C4.W4.T2).

Reuses ArtifactStore for sha256 content-addressed blob storage.
write_shard(episodes) -> sha256 digest.
manifest references shard digests only: {cfg_sha, dataset_sha, env_sha, shards: [sha256]}.
Roundtrip: get(sha) returns exact input bytes.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from judge.artifact_store import ArtifactStore


def _episodes_to_bytes(episodes: list[dict[str, Any]]) -> bytes:
    """Serialize episodes to canonical JSONL bytes (sorted keys for determinism)."""
    lines = [json.dumps(ep, sort_keys=True, default=str) for ep in episodes]
    return "\n".join(lines).encode()


class RolloutStore:
    """Content-addressed shard store for rollout episodes.

    Wraps ArtifactStore: all I/O is sha256-keyed; shards are immutable once written.
    """

    def __init__(self, root: Path) -> None:
        self._store = ArtifactStore(root)

    def write_shard(self, episodes: list[dict[str, Any]]) -> str:
        """Serialize episodes to canonical JSONL and store by sha256.

        Returns sha256 hex digest. Idempotent: same content → same digest.
        """
        content = _episodes_to_bytes(episodes)
        return self._store.put(content)

    def read_shard(self, digest: str) -> list[dict[str, Any]]:
        """Retrieve shard bytes by digest; deserialize JSONL; raises FileNotFoundError if missing."""
        raw = self._store.get(digest)
        return [json.loads(line) for line in raw.decode().splitlines() if line.strip()]

    def contains_shard(self, digest: str) -> bool:
        """True iff shard with this digest is stored."""
        return self._store.contains(digest)

    def build_manifest(
        self,
        *,
        cfg_sha: str,
        dataset_sha: str,
        env_sha: str,
        shards: list[str],
    ) -> dict[str, Any]:
        """Build manifest dict referencing shard digests only (S4.12)."""
        return {
            "cfg_sha": cfg_sha,
            "dataset_sha": dataset_sha,
            "env_sha": env_sha,
            "shards": list(shards),
        }

    def write_manifest(self, manifest: dict[str, Any]) -> str:
        """Store manifest JSON by CAS; return digest."""
        content = json.dumps(manifest, sort_keys=True).encode()
        return self._store.put(content)

    def read_manifest(self, digest: str) -> dict[str, Any]:
        """Retrieve manifest by digest."""
        raw = self._store.get(digest)
        result: dict[str, Any] = json.loads(raw.decode())
        return result
