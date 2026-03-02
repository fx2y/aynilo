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
