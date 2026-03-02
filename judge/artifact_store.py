"""Content-addressed artifact store: sha256-keyed immutable blobs.

Layout: <root>/<digest[:2]>/<digest>
Provides put/get/contains; never re-hashes on put if already present.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def _sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class ArtifactStore:
    """Content-addressed store: blobs keyed by sha256 digest (C3.W2.T4).

    Stored at <root>/<digest[:2]>/<digest> for Git-object-style sharding.
    Immutable: put() is idempotent; same content → same digest always.
    """

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, digest: str) -> Path:
        return self.root / digest[:2] / digest

    def put(self, content: bytes) -> str:
        """Store content; return sha256 hex digest. Idempotent."""
        digest = _sha256_hex(content)
        path = self._path(digest)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        return digest

    def get(self, digest: str) -> bytes:
        """Retrieve blob by digest; raises FileNotFoundError if missing."""
        return self._path(digest).read_bytes()

    def verify(self, digest: str) -> bool:
        """True iff stored bytes hash matches digest (integrity check). False on mismatch or missing."""
        try:
            actual = _sha256_hex(self._path(digest).read_bytes())
        except FileNotFoundError:
            return False
        return actual == digest

    def contains(self, digest: str) -> bool:
        """Return True iff artifact with this digest is stored."""
        return self._path(digest).exists()
