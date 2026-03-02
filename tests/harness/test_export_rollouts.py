"""Tests: export_rollouts CLI + episode_to_trajectory mapping (C7.W7.T1, T2, T6)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_REPO = Path(__file__).parent.parent.parent

_RAW_EVENTS: list[dict[str, Any]] = [
    {"task_id": "task_001", "task_version": "v1", "tool": "bash", "reward": 0.0},
    {"task_id": "task_001", "task_version": "v1", "tool": "python", "reward": 1.0},
]

_EPISODES: list[dict[str, Any]] = [
    {"episode_id": "ep1", "ex_id": "ex/001", "steps": [], "final_reward": 1.0},
    {"episode_id": "ep2", "ex_id": "ex/002", "steps": [], "final_reward": 0.5},
]


def _run_export(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.export_rollouts", *args],
        capture_output=True,
        text=True,
        cwd=str(_REPO),
    )


# ── C7.W7.T1: episode_to_trajectory mapping ──────────────────────────────────


class TestEpisodeToTrajectory:
    def test_returns_required_keys(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory(_EPISODES[0])
        assert "prompt" in traj
        assert "completion" in traj
        assert "reward" in traj
        assert "metadata" in traj

    def test_reward_matches_final_reward(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory(_EPISODES[0])
        assert traj["reward"] == 1.0

    def test_prompt_fallback_to_ex_id(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory({"ex_id": "ex/001", "steps": [], "final_reward": 0.5})
        assert traj["prompt"] == "ex/001"

    def test_metadata_has_episode_id(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory(_EPISODES[0])
        assert traj["metadata"]["episode_id"] == "ep1"

    def test_metadata_has_ex_id(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory(_EPISODES[0])
        assert traj["metadata"]["ex_id"] == "ex/001"

    def test_metadata_step_count(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        ep = {"ex_id": "x", "steps": [{"t": 0, "act": {"tool": "bash"}}], "final_reward": 0.0}
        traj = episode_to_trajectory(ep)
        assert traj["metadata"]["step_count"] == 1

    def test_completion_from_step_acts(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        ep = {
            "ex_id": "x",
            "steps": [
                {"t": 0, "act": {"tool": "bash"}, "obs": {}},
                {"t": 1, "act": {"tool": "python"}, "obs": {}},
            ],
            "final_reward": 1.0,
        }
        traj = episode_to_trajectory(ep)
        assert "bash" in traj["completion"]
        assert "python" in traj["completion"]

    def test_deterministic_same_episode_same_traj(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        t1 = episode_to_trajectory(_EPISODES[0])
        t2 = episode_to_trajectory(_EPISODES[0])
        assert json.dumps(t1, sort_keys=True) == json.dumps(t2, sort_keys=True)

    def test_rollout_episode_model_input(self) -> None:
        from envs.rollout_emit import emit_episode, episode_to_trajectory

        ctx = {
            "ex_id": "ex/001",
            "agent_id": "oracle",
            "model_id": "gpt-4o",
            "task_id": "task_001",
            "task_version": "v1",
        }
        ep = emit_episode(_RAW_EVENTS, **ctx)
        traj = episode_to_trajectory(ep)
        assert traj["reward"] == ep.final_reward
        assert traj["metadata"]["ex_id"] == ep.ex_id

    def test_roundtrip_metadata_episode_id(self) -> None:
        """episode_id in metadata enables reverse lookup."""
        from envs.rollout_emit import emit_episode, episode_to_trajectory

        ctx = {
            "ex_id": "ex/abc",
            "agent_id": "a",
            "model_id": "m",
            "task_id": "t",
            "task_version": "v1",
        }
        ep = emit_episode(_RAW_EVENTS, **ctx)
        traj = episode_to_trajectory(ep)
        assert traj["metadata"]["episode_id"] == ep.episode_id

    def test_zero_reward_sentinel(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        traj = episode_to_trajectory({"ex_id": "x", "steps": []})
        assert traj["reward"] == 0.0

    def test_info_fields_propagated(self) -> None:
        from envs.rollout_emit import episode_to_trajectory

        ep = {
            "ex_id": "x",
            "steps": [],
            "final_reward": 0.5,
            "info": {"tokens_in": 100, "cfg_sha": "abc123"},
        }
        traj = episode_to_trajectory(ep)
        assert traj["metadata"]["tokens_in"] == 100
        assert traj["metadata"]["cfg_sha"] == "abc123"


# ── C7.W7.T2 + T6: exporter CLI ───────────────────────────────────────────────


class TestExportRolloutsCLI:
    def test_help_exits_zero(self) -> None:
        r = _run_export(["--help"])
        assert r.returncode == 0

    def test_missing_manifest_fails(self, tmp_path: Path) -> None:
        r = _run_export(
            ["--manifest", str(tmp_path / "nope.json"), "--out", str(tmp_path / "out.jsonl")]
        )
        assert r.returncode == 2
        assert "not found" in r.stderr.lower() or "error" in r.stderr.lower()

    def test_manifest_missing_shards_key_fails(self, tmp_path: Path) -> None:
        manifest = tmp_path / "bad.json"
        manifest.write_text("{}")
        r = _run_export(["--manifest", str(manifest), "--out", str(tmp_path / "out.jsonl")])
        assert r.returncode == 1
        assert "shards" in r.stderr.lower()

    def test_writes_trajectory_jsonl(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        manifest = {"shards": [digest], "format": "jsonl", "version": "1"}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out_path = tmp_path / "out.jsonl"
        r = _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(out_path),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        assert r.returncode == 0, r.stderr
        assert out_path.exists()
        lines = [json.loads(ln) for ln in out_path.read_text().splitlines() if ln.strip()]
        assert len(lines) == 2  # 2 episodes from 1 shard

    def test_output_has_required_fields(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard([_EPISODES[0]])
        manifest = {"shards": [digest]}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out_path = tmp_path / "out.jsonl"
        _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(out_path),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        lines = [json.loads(ln) for ln in out_path.read_text().splitlines() if ln.strip()]
        traj = lines[0]
        assert "prompt" in traj
        assert "completion" in traj
        assert "reward" in traj
        assert "metadata" in traj

    def test_output_is_deterministic(self, tmp_path: Path) -> None:
        """Same manifest => byte-identical output JSONL (C7.W7.T6)."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        manifest = {"shards": [digest]}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out1 = tmp_path / "out1.jsonl"
        out2 = tmp_path / "out2.jsonl"
        common = [
            "--manifest",
            str(manifest_path),
            "--store",
            str(tmp_path / "store"),
        ]
        _run_export([*common, "--out", str(out1)])
        _run_export([*common, "--out", str(out2)])
        assert out1.read_bytes() == out2.read_bytes()

    def test_emits_export_digest(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard([_EPISODES[0]])
        manifest = {"shards": [digest]}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out_path = tmp_path / "out.jsonl"
        r = _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(out_path),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        assert r.returncode == 0
        assert "export_digest=" in r.stdout

    def test_dry_run_no_output_file(self, tmp_path: Path) -> None:
        manifest = {"shards": []}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out_path = tmp_path / "out.jsonl"
        r = _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(out_path),
                "--dry-run",
            ]
        )
        assert r.returncode == 0
        assert not out_path.exists()
        assert "shards" in r.stdout

    def test_corrupt_shard_fails_closed(self, tmp_path: Path) -> None:
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard(_EPISODES)
        # Corrupt the shard
        shard_path = tmp_path / "store" / digest[:2] / digest
        shard_path.write_bytes(b"corrupt")
        manifest = {"shards": [digest]}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        r = _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(tmp_path / "out.jsonl"),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        assert r.returncode == 3
        assert "integrity" in r.stderr.lower() or "digest" in r.stderr.lower()

    def test_sorted_shards_for_determinism(self, tmp_path: Path) -> None:
        """Shards processed in sorted order regardless of manifest order."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        d1 = store.write_shard([_EPISODES[0]])
        d2 = store.write_shard([_EPISODES[1]])
        # Intentionally reverse order in manifest
        manifest_fwd = {"shards": sorted([d1, d2])}
        manifest_rev = {"shards": sorted([d1, d2], reverse=True)}
        for name, m in [("fwd", manifest_fwd), ("rev", manifest_rev)]:
            p = tmp_path / f"manifest_{name}.json"
            p.write_text(json.dumps(m))
        fwd_out = tmp_path / "fwd.jsonl"
        rev_out = tmp_path / "rev.jsonl"
        _run_export(
            [
                "--manifest",
                str(tmp_path / "manifest_fwd.json"),
                "--out",
                str(fwd_out),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        _run_export(
            [
                "--manifest",
                str(tmp_path / "manifest_rev.json"),
                "--out",
                str(rev_out),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        assert fwd_out.read_bytes() == rev_out.read_bytes()

    def test_provenance_shard_tag_in_output(self, tmp_path: Path) -> None:
        """Each trajectory record includes _shard provenance tag."""
        from envs.rollout_store import RolloutStore

        store = RolloutStore(tmp_path / "store")
        digest = store.write_shard([_EPISODES[0]])
        manifest = {"shards": [digest]}
        manifest_path = tmp_path / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        out_path = tmp_path / "out.jsonl"
        _run_export(
            [
                "--manifest",
                str(manifest_path),
                "--out",
                str(out_path),
                "--store",
                str(tmp_path / "store"),
            ]
        )
        lines = [json.loads(ln) for ln in out_path.read_text().splitlines() if ln.strip()]
        assert lines[0]["_shard"] == digest
