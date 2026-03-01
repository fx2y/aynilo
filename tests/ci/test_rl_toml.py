"""Tests: experiments/c5/rl.toml parses correctly and contains required sections."""

from __future__ import annotations

import tomllib
from pathlib import Path

RL_TOML = Path(__file__).parent.parent.parent / "experiments" / "c5" / "rl.toml"


def _load() -> dict:
    with RL_TOML.open("rb") as f:
        return tomllib.load(f)


class TestRlToml:
    def test_file_exists(self) -> None:
        assert RL_TOML.exists(), f"Missing: {RL_TOML}"

    def test_required_sections(self) -> None:
        cfg = _load()
        for section in ("model", "deployment", "orchestrator", "training", "sentinel"):
            assert section in cfg, f"Missing section [{section}]"

    def test_model_id_is_package_based(self) -> None:
        """env id must be hub-style (org/repo), not a raw filesystem path."""
        cfg = _load()
        env_id = cfg["orchestrator"]["env"]["id"]
        assert "/" in env_id, f"env id must be hub-style (org/repo), got: {env_id!r}"
        assert not env_id.startswith("/"), f"env id must not be absolute path: {env_id!r}"
        assert not env_id.startswith("./"), f"env id must not be relative path: {env_id!r}"

    def test_orchestrator_numeric_bounds(self) -> None:
        cfg = _load()
        orch = cfg["orchestrator"]
        assert orch["n_episodes"] > 0
        assert orch["batch_size"] > 0
        assert orch["concurrency"] > 0
        assert orch["max_turns"] > 0
        assert orch["max_tokens"] > 0
        assert orch["timeout_s"] > 0

    def test_training_bounds(self) -> None:
        cfg = _load()
        tr = cfg["training"]
        assert 0 < tr["lr"] < 1
        assert 0 < tr["clip_ratio"] < 1
        assert tr["kl_coef"] >= 0
        assert tr["n_epochs"] >= 1

    def test_sentinel_section(self) -> None:
        cfg = _load()
        sentinel = cfg["sentinel"]
        assert sentinel["n_samples"] > 0
        assert sentinel["set_id"]

    def test_parser_section(self) -> None:
        cfg = _load()
        p = cfg["parser"]
        assert p["reward_key"]
        assert p["done_reason_key"]
