"""repro CLI: reproduce one episode from a shard by ex_id (C4.G2, C7.W6.T1-T5).

Usage:
    python -m tools.repro --trace <sha256|path> --ex <ex_id> [options]

Backcompat: --trace/--ex/--store/--env behave as before.
New flags (C7.W6.T1):
  --local              Resolve shard from local store only (default).
  --pull-artifacts     Verify + print artifact digests; fail-closed on corrupt blobs (T2).
  --run-tests          After episode lookup, run task tests if task_path in episode.
  --open               Print/open episode JSON path in system viewer (best-effort).
  --backend modal|local  Sandbox backend for reconstruction (T3/T4).
  --reconstruct        Reconstruct local/modal sandbox and run failing cmd (T3/T4).
  --transcript         Emit audit-grade repro transcript with exact harbor command (T5).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

from envs.rollout_store import DigestMismatchError, RolloutStore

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
        help="Verify artifact digests and emit pull hint; fail-closed on corruption (T2)",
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
        help="Sandbox backend for reconstruction (T3/T4)",
    )
    p.add_argument(
        "--reconstruct",
        action="store_true",
        help="Reconstruct sandbox and replay failing command (T3/T4)",
    )
    p.add_argument(
        "--transcript",
        action="store_true",
        help="Print audit-grade repro transcript with exact harbor command (T5)",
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


def _verify_artifacts(episode: dict[str, Any], store: RolloutStore) -> list[str]:
    """Verify all artifact digests in episode; return list of missing/corrupt digest names.

    Raises DigestMismatchError on hash mismatch (fail-closed, C7.W6.T2).
    """
    artifacts = episode.get("artifacts", {})
    if not isinstance(artifacts, dict):
        return []
    missing: list[str] = []
    for name, digest in artifacts.items():
        if not isinstance(digest, str):
            continue
        present = store.verify_blob(digest)  # raises DigestMismatchError on corrupt
        if not present:
            missing.append(name)
    return missing


def _emit_pull_hint(episode: dict[str, Any], store: RolloutStore, store_root: str) -> int:
    """Verify artifact digests + print pull hint; return 0 ok, 3 on missing blobs (C7.W6.T2).

    Fail-closed: DigestMismatchError propagates to caller (corrupt blob = abort).
    """
    artifacts = episode.get("artifacts", {})
    if not isinstance(artifacts, dict) or not artifacts:
        print(f"[pull-artifacts] no artifacts recorded in episode {episode.get('ex_id')}")
        return 0
    missing = _verify_artifacts(episode, store)
    if missing:
        print(
            f"[pull-artifacts] ERROR: {len(missing)} artifact(s) missing from store: {missing}",
            file=sys.stderr,
        )
        return 3
    print(f"[pull-artifacts] store: {store_root}")
    for name, digest in artifacts.items():
        print(f"  {name}: {digest}  [verified]")
    return 0


def _emit_repro_transcript(episode: dict[str, Any], shard_digest: str, store_root: str) -> None:
    """Print audit-grade repro transcript with exact harbor command (C7.W6.T5).

    Uses shlex.join for safe copy/paste. Does not mutate command.
    Source: episode.info.argv (from run metadata) or reconstructed from episode fields.
    """
    info = episode.get("info") or {}
    argv: list[str] | None = info.get("argv") if isinstance(info, dict) else None

    print("[transcript] --- repro transcript ---")
    print(f"[transcript] ex_id:        {episode.get('ex_id')}")
    print(f"[transcript] episode_id:   {episode.get('episode_id', 'unknown')}")
    print(f"[transcript] shard_digest: {shard_digest}")
    print(f"[transcript] store:        {store_root}")

    agent_id = info.get("agent_id", "unknown") if isinstance(info, dict) else "unknown"
    model_id = info.get("model_id", "unknown") if isinstance(info, dict) else "unknown"
    cfg_sha = info.get("cfg_sha", "") if isinstance(info, dict) else ""
    if cfg_sha:
        print(f"[transcript] cfg_sha:      {cfg_sha}")

    if argv:
        print(f"[transcript] command:      {shlex.join(argv)}")
    else:
        # Reconstruct minimal repro command from episode metadata
        repro_cmd = [
            "python",
            "-m",
            "tools.repro",
            "--trace",
            shard_digest,
            "--ex",
            str(episode.get("ex_id", "")),
            "--store",
            store_root,
            "--local",
            "--run-tests",
        ]
        print(f"[transcript] repro_cmd:    {shlex.join(repro_cmd)}")
        # Emit harbor command if we have enough metadata
        harbor_argv = _build_harbor_argv(episode, agent_id, model_id)
        if harbor_argv:
            print(f"[transcript] harbor_cmd:   {shlex.join(harbor_argv)}")
    print("[transcript] --- end transcript ---")


def _build_harbor_argv(episode: dict[str, Any], agent_id: str, model_id: str) -> list[str]:
    """Reconstruct minimal harbor run command from episode metadata."""
    info = episode.get("info") or {}
    dataset_ref = info.get("dataset_ref", "") if isinstance(info, dict) else ""
    if not dataset_ref:
        task_id = episode.get("ex_id", "")
        if not task_id:
            return []
        dataset_ref = str(task_id).split("/")[0] if "/" in str(task_id) else str(task_id)
    return ["harbor", "run", "-d", str(dataset_ref), "--agent", agent_id, "--model", model_id]


def _run_episode_tests(episode: dict[str, Any]) -> int:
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


def _reconstruct_local(episode: dict[str, Any]) -> int:
    """Reconstruct local sandbox and replay failing command (C7.W6.T3).

    Reuses provider ABI: get_provider("local") + run_task via runtime orchestrator.
    Returns exit code (0=ok, 1=task fail, 2=sandbox error).
    Falls back to running tests only if no task image available.
    """
    try:
        from contracts.task import TaskSpec
        from runtime.orchestrator import run_task
        from runtime.provider_factory import get_provider
    except ImportError as exc:
        print(f"[reconstruct] runtime not available: {exc}", file=sys.stderr)
        return _run_episode_tests(episode)

    info = episode.get("info") or {}
    image = info.get("image") if isinstance(info, dict) else None
    cmd = info.get("cmd") if isinstance(info, dict) else None
    task_id = episode.get("ex_id", "repro")

    if not image:
        print("[reconstruct] no image in episode.info; falling back to run-tests", file=sys.stderr)
        return _run_episode_tests(episode)

    task = TaskSpec(
        name=str(task_id),
        version="0.1.0",
        image=str(image),
        cmd=list(cmd) if isinstance(cmd, list) else ["sh", "-c", "true"],
        timeout_s=120,
    )

    try:
        provider = get_provider("local")
        result, _trace = asyncio.run(run_task(provider, task, run_id=f"repro-{task_id}"))
        rc: int = 0 if result.status == "pass" else 1
        print(f"[reconstruct] local sandbox exit: status={result.status}", file=sys.stderr)
        return rc
    except Exception as exc:
        print(f"[reconstruct] local sandbox error: {exc}", file=sys.stderr)
        return 2


def _reconstruct_modal(episode: dict[str, Any]) -> int:
    """Reconstruct modal sandbox and replay failing command (C7.W6.T4).

    Lazy-imports ModalProvider; skips cleanly if modal not installed or no creds.
    Returns exit code (0=ok, 1=fail, 2=modal unavailable/no-creds).
    """
    try:
        import modal as _modal  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        print("[reconstruct:modal] modal not installed; skipping", file=sys.stderr)
        return 2

    try:
        from contracts.task import TaskSpec
        from runtime.orchestrator import run_task
        from runtime.provider_factory import get_provider
    except ImportError as exc:
        print(f"[reconstruct:modal] runtime not available: {exc}", file=sys.stderr)
        return 2

    info = episode.get("info") or {}
    image = info.get("image") if isinstance(info, dict) else None
    cmd = info.get("cmd") if isinstance(info, dict) else None
    task_id = episode.get("ex_id", "repro")

    if not image:
        print("[reconstruct:modal] no image in episode.info; skipping", file=sys.stderr)
        return 2

    task = TaskSpec(
        name=str(task_id),
        version="0.1.0",
        image=str(image),
        cmd=list(cmd) if isinstance(cmd, list) else ["sh", "-c", "true"],
        timeout_s=120,
    )

    try:
        provider = get_provider("modal")
        result, _trace = asyncio.run(run_task(provider, task, run_id=f"repro-modal-{task_id}"))
        rc = 0 if result.status == "pass" else 1
        print(f"[reconstruct:modal] exit: status={result.status}", file=sys.stderr)
        return rc
    except Exception as exc:
        print(f"[reconstruct:modal] error (creds?): {exc}", file=sys.stderr)
        return 2


def _open_episode(episode: dict[str, Any], out_path: Path | None) -> None:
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

    # ── C7.W6.T2: fail-closed digest verification before replay ───────────
    try:
        store.verify_shard(digest)
    except DigestMismatchError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    episodes = store.read_shard(digest)
    matches = [ep for ep in episodes if ep.get("ex_id") == args.ex]
    if not matches:
        print(f"ERROR: ex_id not found: {args.ex}", file=sys.stderr)
        return 2

    episode = matches[0]

    # ── C7.W6.T2: artifact pin verification ───────────────────────────────
    if args.pull_artifacts:
        try:
            rc = _emit_pull_hint(episode, store, args.store)
        except DigestMismatchError as exc:
            print(f"ERROR: artifact integrity violation: {exc}", file=sys.stderr)
            return 3
        if rc != 0:
            return rc

    # ── C7.W6.T5: audit transcript ────────────────────────────────────────
    if args.transcript:
        _emit_repro_transcript(episode, digest, args.store)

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

    # ── C7.W6.T3/T4: sandbox reconstruction ──────────────────────────────
    if args.reconstruct:
        rc = _reconstruct_modal(episode) if args.backend == "modal" else _reconstruct_local(episode)
        if rc not in (0, 2):  # 2 = skipped/unavailable is non-fatal for repro
            return rc

    return 0


if __name__ == "__main__":
    sys.exit(main())
