"""RolloutStore: CAS shard store for rollout episodes (C4.W4.T1, C4.W4.T2, C7.W6.T2).

Frozen format: jsonl only. Parquet and any other format rejected at I/O boundary.
write_shard(episodes) -> sha256 digest. manifest includes format+version fields.
Roundtrip: get(sha) returns exact input bytes.
Integrity: verify_shard(digest) checks stored bytes hash before replay (fail-closed).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from judge.artifact_store import ArtifactStore

# Frozen shard format constants (C4.W4.T1).
SHARD_FORMAT: str = "jsonl"
SHARD_VERSION: str = "1"
_UNSUPPORTED: frozenset[str] = frozenset({".parquet", ".parq", ".arrow"})


class UnsupportedFormatError(ValueError):
    """Raised when a shard path uses a format other than jsonl."""


class DigestMismatchError(ValueError):
    """Raised when stored blob bytes do not match the expected digest (C7.W6.T2)."""


def assert_supported_format(path: Path) -> None:
    """Raise UnsupportedFormatError if path extension indicates unsupported format."""
    ext = path.suffix.lower()
    if ext in _UNSUPPORTED or (ext == "" and path.name.endswith(".parquet")):
        raise UnsupportedFormatError(
            f"Unsupported shard format '{ext}': only jsonl is accepted. Got: {path}"
        )
    # Also block if any stem suffix is parquet (e.g. foo.parquet.zst not supported)
    for part in path.name.lower().split("."):
        if part in ("parquet", "parq", "arrow"):
            raise UnsupportedFormatError(
                f"Unsupported shard format in name '{path.name}': only jsonl is accepted."
            )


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

    def verify_shard(self, digest: str) -> bool:
        """Verify stored shard integrity: True iff sha256(bytes)==digest (C7.W6.T2).

        Raises DigestMismatchError on hash mismatch; returns False if shard absent.
        """
        if not self._store.contains(digest):
            return False
        ok = self._store.verify(digest)
        if not ok:
            raise DigestMismatchError(
                f"Shard digest mismatch: stored bytes do not hash to {digest}"
            )
        return True

    def verify_blob(self, digest: str) -> bool:
        """Verify arbitrary stored blob integrity (episode artifacts).

        Returns False if absent; raises DigestMismatchError on hash mismatch.
        """
        if not self._store.contains(digest):
            return False
        ok = self._store.verify(digest)
        if not ok:
            raise DigestMismatchError(f"Blob digest mismatch: {digest}")
        return True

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
        """Build manifest dict with format+version (C4.W4.T1) + shard digests."""
        return {
            "format": SHARD_FORMAT,
            "version": SHARD_VERSION,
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
