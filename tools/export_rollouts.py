"""export_rollouts: export shard rollouts to verifiers trajectory JSONL (C7.W7.T2).

Usage:
    python -m tools.export_rollouts --manifest <manifest.json> --out <out.jsonl> [--store <root>]

Deterministic: input digest list sorted; output trajectory records stable.
Same manifest => byte-identical output JSONL.
Mapping: episode_to_trajectory from envs.rollout_emit (C7.W7.T1).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from envs.rollout_emit import episode_to_trajectory
from envs.rollout_store import DigestMismatchError, RolloutStore

_DEFAULT_STORE_ROOT = Path.home() / ".cache" / "rlft" / "shards"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="export_rollouts",
        description="Export rollout shards to verifiers trajectory JSONL.",
    )
    p.add_argument("--manifest", required=True, help="Manifest JSON file (from RolloutStore)")
    p.add_argument("--out", required=True, help="Output trajectory JSONL path")
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="CAS store root")
    p.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip shard digest verification (not recommended)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print export digest and shard count; do not write output",
    )
    return p.parse_args(argv)


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    """Load and validate manifest JSON; raise ValueError on missing shards key."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    if "shards" not in manifest:
        raise ValueError(f"Manifest missing 'shards' key: {manifest_path}")
    return manifest


def export_shards(
    manifest: dict[str, Any],
    store: RolloutStore,
    *,
    verify: bool = True,
) -> list[dict[str, Any]]:
    """Load episodes from shards, apply trajectory mapping, return sorted trajectory records.

    Deterministic: shards sorted by digest before processing.
    Raises DigestMismatchError if verify=True and any shard is corrupt.
    """
    shards: list[str] = sorted(manifest.get("shards", []))  # sort for determinism
    trajectories: list[dict[str, Any]] = []
    for digest in shards:
        if verify:
            ok = store.verify_shard(digest)
            if not ok:
                raise FileNotFoundError(f"Shard not found in store: {digest}")
        episodes = store.read_shard(digest)
        for ep in episodes:
            traj = episode_to_trajectory(ep)
            traj["_shard"] = digest  # provenance tag for traceability
            trajectories.append(traj)
    return trajectories


def write_trajectories(trajectories: list[dict[str, Any]], out_path: Path) -> str:
    """Write trajectory records as JSONL; return sha256 of output bytes (audit digest)."""
    import hashlib

    lines = [json.dumps(t, sort_keys=True) for t in trajectories]
    content = "\n".join(lines).encode("utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(content)
    return hashlib.sha256(content).hexdigest()


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    try:
        manifest = load_manifest(Path(args.manifest))
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    store = RolloutStore(Path(args.store))
    shards: list[str] = manifest.get("shards", [])

    if args.dry_run:
        print(f"manifest: {args.manifest}")
        print(f"shards:   {len(shards)}")
        print(f"store:    {args.store}")
        print(f"out:      {args.out}")
        # Emit provenance fields from manifest
        for key in ("cfg_sha", "dataset_sha", "env_sha", "format", "version"):
            if key in manifest:
                print(f"{key}: {manifest[key]}")
        return 0

    try:
        trajectories = export_shards(manifest, store, verify=not args.no_verify)
    except DigestMismatchError as exc:
        print(f"ERROR: digest integrity violation: {exc}", file=sys.stderr)
        return 3
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    export_digest = write_trajectories(trajectories, out_path)
    print(f"exported {len(trajectories)} trajectories to {out_path}")
    print(f"export_digest={export_digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
