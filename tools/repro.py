"""repro CLI: reproduce one episode from a shard by ex_id (C4.G2, S4.13).

Usage: python -m tools.repro --env aynilo-bridge --trace traces/<sha>.jsonl.zst --ex <ex_id>

Reads shard by digest, finds episode by ex_id, prints to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from envs.rollout_store import RolloutStore

_DEFAULT_STORE_ROOT = Path.home() / ".cache" / "rlft" / "shards"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="repro",
        description="Reproduce one episode from a CAS shard by ex_id.",
    )
    p.add_argument("--env", required=False, help="Environment name (informational)")
    p.add_argument("--trace", required=True, help="Shard digest (sha256 hex) or path")
    p.add_argument("--ex", required=True, help="Example ID to reproduce")
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="CAS store root")
    return p.parse_args(argv)


def _resolve_digest(trace: str) -> str:
    """Accept sha256 hex or path with sha256 basename."""
    p = Path(trace)
    return p.stem.split(".")[0] if p.exists() or len(trace) != 64 else trace


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    digest = _resolve_digest(args.trace)
    store = RolloutStore(Path(args.store))
    if not store.contains_shard(digest):
        print(f"ERROR: shard not found: {digest}", file=sys.stderr)
        return 2
    episodes = store.read_shard(digest)
    matches = [ep for ep in episodes if ep.get("ex_id") == args.ex]
    if not matches:
        print(f"ERROR: ex_id not found: {args.ex}", file=sys.stderr)
        return 2
    print(json.dumps(matches[0], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
