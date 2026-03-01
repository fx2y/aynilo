"""shard_write CLI: serialize rollout JSONL to compressed shard (C4.G2, S4.11).

Usage: python -m tools.shard_write --in rollouts.jsonl --out rollouts.jsonl.zst

Reads JSONL episodes, writes sha256-keyed CAS shard via RolloutStore.
Prints digest to stdout for manifest assembly.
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
        prog="shard_write",
        description="Write rollout JSONL to CAS shard store; emit sha256 digest.",
    )
    p.add_argument("--in", dest="input", required=True, help="Input JSONL file path")
    p.add_argument(
        "--out", dest="output", required=False, help="Ignored; kept for CLI compat (S4.11)"
    )
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="CAS store root")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    in_path = Path(args.input)
    if not in_path.exists():
        print(f"ERROR: input file not found: {in_path}", file=sys.stderr)
        return 2
    episodes = [json.loads(line) for line in in_path.read_text().splitlines() if line.strip()]
    store = RolloutStore(Path(args.store))
    digest = store.write_shard(episodes)
    print(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
