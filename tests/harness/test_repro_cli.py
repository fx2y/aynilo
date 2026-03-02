"""Tests: repro CLI and shard_write CLI (C4.G2)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_TOOLS = Path(__file__).parent.parent.parent / "tools"


def _run(module: str, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", f"tools.{module}", *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else str(Path(__file__).parent.parent.parent),
    )


_EPISODES: list[dict[str, Any]] = [
    {"episode_id": "ep1", "ex_id": "ex/001", "steps": [], "final_reward": 1.0},
    {"episode_id": "ep2", "ex_id": "ex/002", "steps": [], "final_reward": 0.5},
]


class TestShardWriteCLI:
    def test_help_exits_zero(self) -> None:
        r = _run("shard_write", ["--help"])
        assert r.returncode == 0

    def test_missing_input_fails(self, tmp_path: Path) -> None:
        r = _run("shard_write", ["--in", str(tmp_path / "nope.jsonl")])
        assert r.returncode == 2
        assert "not found" in r.stderr

    def test_write_emits_digest(self, tmp_path: Path) -> None:
        in_file = tmp_path / "rollouts.jsonl"
        in_file.write_text("\n".join(json.dumps(ep, sort_keys=True) for ep in _EPISODES))
        store_dir = tmp_path / "store"
        r = _run("shard_write", ["--in", str(in_file), "--store", str(store_dir)])
        assert r.returncode == 0
        digest = r.stdout.strip()
        assert len(digest) == 64

    def test_digest_stable_across_runs(self, tmp_path: Path) -> None:
        in_file = tmp_path / "rollouts.jsonl"
        in_file.write_text("\n".join(json.dumps(ep, sort_keys=True) for ep in _EPISODES))
        store_dir = tmp_path / "store"
        r1 = _run("shard_write", ["--in", str(in_file), "--store", str(store_dir)])
        r2 = _run("shard_write", ["--in", str(in_file), "--store", str(store_dir)])
        assert r1.stdout.strip() == r2.stdout.strip()


class TestReproCLI:
    def test_help_exits_zero(self) -> None:
        r = _run("repro", ["--help"])
        assert r.returncode == 0

    def test_missing_shard_fails(self, tmp_path: Path) -> None:
        store_dir = tmp_path / "store"
        store_dir.mkdir()
        r = _run(
            "repro",
            [
                "--trace",
                "a" * 64,
                "--ex",
                "ex/001",
                "--store",
                str(store_dir),
            ],
        )
        assert r.returncode == 2
        assert "not found" in r.stderr

    def test_repro_finds_episode(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
            ],
        )
        assert r.returncode == 0
        out = json.loads(r.stdout)
        assert out["ex_id"] == "ex/001"

    def test_repro_missing_ex_id_fails(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/NOTEXIST",
                "--store",
                str(tmp_path / "store"),
            ],
        )
        assert r.returncode == 2

    def test_repro_env_flag_ignored(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--env",
                "aynilo-bridge",
                "--trace",
                digest,
                "--ex",
                "ex/002",
                "--store",
                str(tmp_path / "store"),
            ],
        )
        assert r.returncode == 0
        out = json.loads(r.stdout)
        assert out["ex_id"] == "ex/002"


# ── C7.W6.T1: expanded CLI flags ──────────────────────────────────────────────


class TestReproCLIExpanded:
    def test_local_flag_backcompat(self, tmp_path: Path) -> None:
        """--local flag present but behaviour unchanged."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            ["--trace", digest, "--ex", "ex/001", "--store", str(tmp_path / "store"), "--local"],
        )
        assert r.returncode == 0
        out = json.loads(r.stdout)
        assert out["ex_id"] == "ex/001"

    def test_pull_artifacts_no_artifacts_no_crash(self, tmp_path: Path) -> None:
        """--pull-artifacts on episode with no artifacts field is graceful."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--pull-artifacts",
            ],
        )
        assert r.returncode == 0
        # stdout has the JSON episode; pull-artifacts hint is part of output
        assert "ex/001" in r.stdout

    def test_out_flag_writes_file(self, tmp_path: Path) -> None:
        """--out writes episode JSON to file; stdout is empty."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        out_file = tmp_path / "ep.json"
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--out",
                str(out_file),
            ],
        )
        assert r.returncode == 0
        assert out_file.exists()
        out = json.loads(out_file.read_text())
        assert out["ex_id"] == "ex/001"

    def test_backend_flag_ignored_gracefully(self, tmp_path: Path) -> None:
        """--backend is informational; should not change exit code."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--backend",
                "modal",
            ],
        )
        assert r.returncode == 0

    def test_run_tests_no_task_path_exits_zero(self, tmp_path: Path) -> None:
        """--run-tests with episode lacking task_path is graceful (exit 0)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--run-tests",
            ],
        )
        assert r.returncode == 0


# ── C7.W6.T6: Repro determinism + pin verify tests ────────────────────────────


class TestReproProvenanceAndDeterminism:
    """Same shard+ex_id => identical output across N runs (C7.W6.T6)."""

    def test_same_shard_same_output_twice(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        common = ["--trace", digest, "--ex", "ex/001", "--store", str(tmp_path / "store")]
        r1 = _run("repro", common)
        r2 = _run("repro", common)
        assert r1.returncode == r2.returncode == 0
        assert json.loads(r1.stdout) == json.loads(r2.stdout)

    def test_repeated_repro_same_episode_id(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        common = ["--trace", digest, "--ex", "ex/002", "--store", str(tmp_path / "store")]
        out1 = json.loads(_run("repro", common).stdout)
        out2 = json.loads(_run("repro", common).stdout)
        assert out1.get("episode_id") == out2.get("episode_id")

    def test_transcript_flag_no_crash(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--transcript",
            ],
        )
        assert r.returncode == 0
        assert "transcript" in r.stdout

    def test_transcript_contains_shard_digest(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--transcript",
            ],
        )
        assert r.returncode == 0
        assert digest in r.stdout

    def test_verify_shard_integrity_pass(self, tmp_path: Path) -> None:
        """verify_shard returns True for intact shard (C7.W6.T2)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        assert store.verify_shard(digest) is True

    def test_verify_shard_missing_returns_false(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        assert store.verify_shard("a" * 64) is False

    def test_verify_shard_corrupt_raises_digest_mismatch(self, tmp_path: Path) -> None:
        import pytest

        from envs.rollout_store import DigestMismatchError, RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        # Corrupt the shard file directly
        store_root = tmp_path / "store"
        shard_path = store_root / digest[:2] / digest
        shard_path.write_bytes(b"corrupted content")
        with pytest.raises(DigestMismatchError):
            store.verify_shard(digest)

    def test_pull_artifacts_verifies_present_blobs(self, tmp_path: Path) -> None:
        """--pull-artifacts exits 0 and shows [verified] when artifacts present and valid."""
        import hashlib

        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        blob = b"test artifact content"
        blob_digest = hashlib.sha256(blob).hexdigest()
        store._store.put(blob)
        episode_with_artifact = {
            "episode_id": "ep_art",
            "ex_id": "ex/art",
            "steps": [],
            "final_reward": 1.0,
            "artifacts": {"output.txt": blob_digest},
        }
        digest = store.write_shard([episode_with_artifact])
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/art",
                "--store",
                str(tmp_path / "store"),
                "--pull-artifacts",
            ],
        )
        assert r.returncode == 0
        assert "[verified]" in r.stdout

    def test_pull_artifacts_missing_blob_fails_closed(self, tmp_path: Path) -> None:
        """--pull-artifacts exits 3 when artifact digest not in store (fail-closed)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        episode_missing = {
            "episode_id": "ep_miss",
            "ex_id": "ex/miss",
            "steps": [],
            "final_reward": 0.0,
            "artifacts": {"missing.txt": "a" * 64},
        }
        digest = store.write_shard([episode_missing])
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/miss",
                "--store",
                str(tmp_path / "store"),
                "--pull-artifacts",
            ],
        )
        assert r.returncode == 3
        assert "missing" in r.stderr.lower()

    def test_reconstruct_flag_no_crash_without_image(self, tmp_path: Path) -> None:
        """--reconstruct with episode lacking image exits gracefully (rc in 0,1,2)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--reconstruct",
            ],
        )
        assert r.returncode in (0, 1, 2)

    def test_backend_modal_reconstruct_skips_cleanly(self, tmp_path: Path) -> None:
        """--backend modal --reconstruct skips cleanly when modal not installed (rc in 0,2)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        r = _run(
            "repro",
            [
                "--trace",
                digest,
                "--ex",
                "ex/001",
                "--store",
                str(tmp_path / "store"),
                "--backend",
                "modal",
                "--reconstruct",
            ],
        )
        # 2 = modal unavailable (skip), 0 = success; never crash
        assert r.returncode in (0, 2)
