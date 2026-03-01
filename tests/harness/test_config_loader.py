"""Tests: TOML arg model + loader precedence (C4.W1.T3)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from envs.config import EnvArgs
from harness.config_loader import load_env_args

_TOML_ROOT = Path(__file__).parent.parent.parent / "env_args.toml"


class TestEnvArgsModel:
    def test_defaults(self) -> None:
        a = EnvArgs()
        assert a.seed == 0
        assert a.max_turns == 10
        assert a.timeout_s == 120
        assert a.tool_budget == 64

    def test_custom_values(self) -> None:
        a = EnvArgs(seed=42, max_turns=5, timeout_s=60, tool_budget=32)
        assert a.seed == 42
        assert a.max_turns == 5

    def test_seed_ge_zero(self) -> None:
        with pytest.raises(ValidationError):
            EnvArgs(seed=-1)

    def test_max_turns_ge_one(self) -> None:
        with pytest.raises(ValidationError):
            EnvArgs(max_turns=0)

    def test_timeout_s_ge_one(self) -> None:
        with pytest.raises(ValidationError):
            EnvArgs(timeout_s=0)

    def test_tool_budget_ge_one(self) -> None:
        with pytest.raises(ValidationError):
            EnvArgs(tool_budget=0)

    def test_frozen(self) -> None:
        a = EnvArgs()
        with pytest.raises(ValidationError):
            a.seed = 99  # type: ignore[misc]

    def test_json_round_trip(self) -> None:
        a = EnvArgs(seed=7, max_turns=3)
        b = EnvArgs.model_validate(a.model_dump(mode="json"))
        assert a == b


class TestLoadEnvArgs:
    def test_loads_from_default_path(self) -> None:
        args, digest = load_env_args()
        assert isinstance(args, EnvArgs)
        assert len(digest) == 16

    def test_loads_from_explicit_path(self) -> None:
        args, _ = load_env_args(_TOML_ROOT)
        assert args.seed == 0
        assert args.max_turns == 10

    def test_env_override(self) -> None:
        args, _ = load_env_args(env_overrides={"seed": 99})
        assert args.seed == 99

    def test_cli_override_beats_env(self) -> None:
        args, _ = load_env_args(env_overrides={"seed": 99}, cli_overrides={"seed": 7})
        assert args.seed == 7

    def test_same_inputs_same_digest(self) -> None:
        _, d1 = load_env_args()
        _, d2 = load_env_args()
        assert d1 == d2

    def test_different_overrides_different_digest(self) -> None:
        _, d1 = load_env_args(cli_overrides={"seed": 1})
        _, d2 = load_env_args(cli_overrides={"seed": 2})
        assert d1 != d2

    def test_custom_toml(self, tmp_path: Path) -> None:
        toml = tmp_path / "env.toml"
        toml.write_text("[env.args]\nseed = 42\nmax_turns = 5\ntimeout_s = 60\ntool_budget = 16\n")
        args, digest = load_env_args(toml)
        assert args.seed == 42
        assert args.max_turns == 5
        assert len(digest) == 16

    def test_cli_override_none_ignored(self) -> None:
        args, _ = load_env_args(cli_overrides={"seed": None})
        assert args.seed == 0

    def test_toml_file_parses_env_args_block(self) -> None:
        raw = tomllib.loads(_TOML_ROOT.read_text())
        assert "env" in raw
        assert "args" in raw["env"]
