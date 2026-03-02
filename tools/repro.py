"""repro CLI: reproduce one episode from a shard by ex_id (C4.G2, C7.W6.T1).

Usage:
    python -m tools.repro --trace <sha256|path> --ex <ex_id> [options]

Backcompat: --trace/--ex/--store/--env behave as before.
New flags (C7.W6.T1):
  --local              Resolve shard from local store only (default).
  --pull-artifacts     Print artifact pull command hint (no-op when store is local CAS).
  --run-tests          After episode lookup, run task tests if task_path in episode.
  --open               Print/open episode JSON path in system viewer (best-effort).
  --backend modal|local  Sandbox backend hint for reconstruction (informational).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from envs.rollout_store import RolloutStore

_DEFAULT_STORE_ROOT = Path.home() / ".cache" / "rlft" / "shards"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="repro",
        description="Reproduce one episode from a CAS shard by ex_id.",
    )
    # ── Existing (backcompat) ──────────────────────────────────────────────
    p.add_argument("--env", required=False, help="Environment name (informational)")
    p.add_argument("--trace", required=True, help="Shard digest (sha256 hex) or path")
    p.add_argument("--ex", required=True, help="Example ID to reproduce")
    p.add_argument("--store", default=str(_DEFAULT_STORE_ROOT), help="CAS store root")
    # ── New flags (C7.W6.T1) ───────────────────────────────────────────────
    p.add_argument(
        "--local",
        action="store_true",
        default=True,
        help="Resolve shard from local CAS store (default; flag preserved for contract)",
    )
    p.add_argument(
        "--pull-artifacts",
        action="store_true",
        help="Emit artifact pull hint for the matched episode",
    )
    p.add_argument(
        "--run-tests",
        action="store_true",
        help="Run task tests (tests/test.sh or run-tests.sh) if task_path present in episode",
    )
    p.add_argument(
        "--open",
        action="store_true",
        dest="open_viewer",
        help="Open episode JSON in system viewer (best-effort; no-op if unavailable)",
    )
    p.add_argument(
        "--backend",
        choices=["local", "modal"],
        default="local",
        help="Sandbox backend hint for reconstruction context (informational)",
    )
    p.add_argument(
        "--out",
        default=None,
        help="Write episode JSON to this path instead of stdout",
    )
    return p.parse_args(argv)


def _resolve_digest(trace: str) -> str:
    """Accept sha256 hex or path with sha256 basename."""
    p = Path(trace)
    return p.stem.split(".")[0] if p.exists() or len(trace) != 64 else trace


def _emit_pull_hint(episode: dict[str, object], store_root: str) -> None:
    """Print artifact pull command hint; no-op if no artifacts in episode."""
    artifacts = episode.get("artifacts", {})
    if not artifacts:
        print(f"[pull-artifacts] no artifacts recorded in episode {episode.get('ex_id')}")
        return
    print(f"[pull-artifacts] store: {store_root}")
    for name, digest in artifacts.items() if isinstance(artifacts, dict) else []:
        print(f"  {name}: {digest}")


def _run_episode_tests(episode: dict[str, object]) -> int:
    """Run task tests if task_path in episode; return exit code."""
    task_path = episode.get("task_path") or episode.get("task")
    if not task_path:
        print("[run-tests] no task_path in episode; skipping", file=sys.stderr)
        return 0
    root = Path(str(task_path))
    if not root.exists():
        print(f"[run-tests] task_path not found: {root}", file=sys.stderr)
        return 1
    strict = root / "tests" / "test.sh"
    legacy = root / "run-tests.sh"
    if strict.exists():
        cmd = ["bash", "tests/test.sh"]
    elif legacy.exists():
        cmd = ["bash", "run-tests.sh"]
    else:
        cmd = ["pytest", "-q", "--maxfail=1"]
    proc = subprocess.run(cmd, cwd=str(root), check=False)
    return proc.returncode


def _open_episode(episode: dict[str, object], out_path: Path | None) -> None:
    """Open episode JSON in system viewer if possible; else print path."""
    target = out_path
    if target is None:
        import tempfile

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(json.dumps(episode, indent=2))
            target = Path(tmp.name)
    opener = os.environ.get("BROWSER") or ("open" if sys.platform == "darwin" else "xdg-open")
    try:
        subprocess.run([opener, str(target)], check=False, timeout=3)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        print(f"[open] episode JSON: {target}")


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

    episode = matches[0]

    # ── New flag actions ──────────────────────────────────────────────────
    if args.pull_artifacts:
        _emit_pull_hint(episode, args.store)

    out_path: Path | None = Path(args.out) if args.out else None

    payload = json.dumps(episode, indent=2)
    if out_path:
        out_path.write_text(payload, encoding="utf-8")
    else:
        print(payload)

    if args.open_viewer:
        _open_episode(episode, out_path)

    if args.run_tests:
        rc = _run_episode_tests(episode)
        if rc != 0:
            return rc

    return 0


if __name__ == "__main__":
    sys.exit(main())
