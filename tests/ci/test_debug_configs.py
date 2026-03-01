"""Tests: single-GPU debug config trio sanity (C5.W5.T1).

All three debug entrypoints must be valid TOML with required fields.
Debug configs must be smaller/lighter than rl.toml (sanity constraint).
"""

from __future__ import annotations

import tomllib
from pathlib import Path

_DEBUG = Path(__file__).parent.parent.parent / "experiments" / "c5" / "debug"
_TRAIN = _DEBUG / "train.toml"
_INFER = _DEBUG / "infer.toml"
_ORCH = _DEBUG / "orch.toml"


def _load(path: Path) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


class TestTrainDebugToml:
    def test_file_exists(self) -> None:
        assert _TRAIN.exists()

    def test_is_valid_toml(self) -> None:
        cfg = _load(_TRAIN)
        assert isinstance(cfg, dict)

    def test_has_model_section(self) -> None:
        cfg = _load(_TRAIN)
        assert "model" in cfg
        assert "name" in cfg["model"]

    def test_max_steps_tiny(self) -> None:
        cfg = _load(_TRAIN)
        assert cfg.get("max_steps", 1) <= 10

    def test_seq_len_small(self) -> None:
        cfg = _load(_TRAIN)
        assert cfg.get("seq_len", 4096) <= 256

    def test_single_gpu(self) -> None:
        cfg = _load(_TRAIN)
        assert cfg.get("deployment", {}).get("num_train_gpus", 1) == 1


class TestInferDebugToml:
    def test_file_exists(self) -> None:
        assert _INFER.exists()

    def test_is_valid_toml(self) -> None:
        cfg = _load(_INFER)
        assert isinstance(cfg, dict)

    def test_has_model_section(self) -> None:
        cfg = _load(_INFER)
        assert "model" in cfg
        assert "name" in cfg["model"]

    def test_single_infer_gpu(self) -> None:
        cfg = _load(_INFER)
        assert cfg.get("deployment", {}).get("num_infer_gpus", 1) == 1

    def test_max_model_len_small(self) -> None:
        cfg = _load(_INFER)
        assert cfg.get("deployment", {}).get("max_model_len", 4096) <= 1024


class TestOrchDebugToml:
    def test_file_exists(self) -> None:
        assert _ORCH.exists()

    def test_is_valid_toml(self) -> None:
        cfg = _load(_ORCH)
        assert isinstance(cfg, dict)

    def test_has_orchestrator_section(self) -> None:
        cfg = _load(_ORCH)
        assert "orchestrator" in cfg

    def test_n_episodes_tiny(self) -> None:
        cfg = _load(_ORCH)
        assert cfg["orchestrator"].get("n_episodes", 64) <= 4

    def test_env_id_hub_style(self) -> None:
        cfg = _load(_ORCH)
        envs = cfg["orchestrator"].get("env", [])
        if isinstance(envs, list):
            for env in envs:
                assert "/" in env["id"]
        elif isinstance(envs, dict):
            assert "/" in envs["id"]

    def test_max_tokens_small(self) -> None:
        cfg = _load(_ORCH)
        assert cfg["orchestrator"].get("max_tokens", 512) <= 128
