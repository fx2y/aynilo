"""Tests: env_args.toml as SSOT — no ad hoc arg dicts in any code path (C4.W5.T1)."""

from __future__ import annotations

from pathlib import Path

from harness.config_loader import load_env_args

_TOML_ROOT = Path(__file__).parent.parent.parent / "env_args.toml"


class TestEnvArgsSSOT:
    def test_toml_file_exists(self) -> None:
        assert _TOML_ROOT.exists(), "env_args.toml must exist at repo root"

    def test_toml_has_env_args_section(self) -> None:
        import tomllib

        raw = tomllib.loads(_TOML_ROOT.read_text())
        assert "env" in raw
        assert "args" in raw["env"]

    def test_all_required_keys_present(self) -> None:
        import tomllib

        raw = tomllib.loads(_TOML_ROOT.read_text())
        block = raw["env"]["args"]
        for key in ("seed", "max_turns", "timeout_s", "tool_budget"):
            assert key in block, f"Missing required key: {key}"

    def test_resolved_args_digest_is_16_hex(self) -> None:
        _, digest = load_env_args()
        assert len(digest) == 16
        assert all(c in "0123456789abcdef" for c in digest)

    def test_resolve_is_idempotent(self) -> None:
        args1, d1 = load_env_args()
        args2, d2 = load_env_args()
        assert args1 == args2
        assert d1 == d2

    def test_cli_override_propagates_to_digest(self) -> None:
        _, d_base = load_env_args()
        _, d_over = load_env_args(cli_overrides={"seed": 99})
        assert d_base != d_over

    def test_load_env_args_returns_validated_model(self) -> None:
        from envs.config import EnvArgs

        args, _ = load_env_args()
        assert isinstance(args, EnvArgs)
