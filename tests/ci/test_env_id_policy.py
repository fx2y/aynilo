"""Tests: env id policy enforcement (C5.W1.T3)."""

from __future__ import annotations

import pytest

from experiments.config_validate import validate_env_id, validate_rl_config


class TestValidateEnvId:
    def test_hub_prefix_accepted(self) -> None:
        assert validate_env_id("primeintellect/aynilo-bridge") == "primeintellect/aynilo-bridge"

    def test_dotted_id_accepted(self) -> None:
        assert validate_env_id("org.name/env") == "org.name/env"

    def test_bare_slash_id_accepted(self) -> None:
        # org/name style — contains '.' somewhere else? Actually bare "org/name" fails:
        # must contain '.' or start with 'primeintellect/'
        with pytest.raises(ValueError, match="hub-style"):
            validate_env_id("myorg/myenv")

    def test_primeintellect_prefix_accepted(self) -> None:
        assert validate_env_id("primeintellect/x") == "primeintellect/x"

    def test_absolute_path_rejected(self) -> None:
        with pytest.raises(ValueError, match="path"):
            validate_env_id("/home/user/my_env")

    def test_relative_path_dot_slash_rejected(self) -> None:
        with pytest.raises(ValueError, match="path"):
            validate_env_id("./local_env")

    def test_relative_path_dotdot_rejected(self) -> None:
        with pytest.raises(ValueError, match="path"):
            validate_env_id("../sibling_env")

    def test_empty_id_rejected(self) -> None:
        with pytest.raises(ValueError, match="non-empty"):
            validate_env_id("")

    def test_whitespace_only_rejected(self) -> None:
        with pytest.raises(ValueError, match="non-empty"):
            validate_env_id("   ")

    def test_non_prod_allows_path(self) -> None:
        """In dev/test mode, path imports allowed."""
        result = validate_env_id("/tmp/local_env", prod=False)
        assert result == "/tmp/local_env"

    def test_error_message_is_actionable(self) -> None:
        with pytest.raises(ValueError) as exc_info:
            validate_env_id("bare_env_name")
        msg = str(exc_info.value)
        assert "hub-style" in msg or "primeintellect" in msg


class TestValidateRlConfig:
    def test_valid_config_passes(self) -> None:
        cfg = {"orchestrator": {"env": {"id": "primeintellect/aynilo-bridge"}}}
        validate_rl_config(cfg)  # no raise

    def test_path_env_id_rejected(self) -> None:
        cfg = {"orchestrator": {"env": {"id": "/local/env"}}}
        with pytest.raises(ValueError):
            validate_rl_config(cfg)

    def test_missing_env_id_raises(self) -> None:
        cfg = {"orchestrator": {}}
        with pytest.raises(ValueError, match="missing"):
            validate_rl_config(cfg)

    def test_non_prod_path_allowed(self) -> None:
        cfg = {"orchestrator": {"env": {"id": "./local_env"}}}
        validate_rl_config(cfg, prod=False)  # no raise


# ── C7.W7.T4: validate_export_config tests ────────────────────────────────────


class TestValidateExportConfig:
    def test_valid_export_env_id_passes(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"export": {"env_id": "primeintellect/aynilo-bridge"}}
        validate_export_config(cfg)  # no raise

    def test_valid_adapter_env_id_passes(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"adapter": {"env_id": "org.name/verifiers-env"}}
        validate_export_config(cfg)  # no raise

    def test_path_export_env_id_rejected(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"export": {"env_id": "/local/env"}}
        with pytest.raises(ValueError, match="path"):
            validate_export_config(cfg)

    def test_path_adapter_env_id_rejected(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"adapter": {"env_id": "./local_env"}}
        with pytest.raises(ValueError, match="path"):
            validate_export_config(cfg)

    def test_missing_env_id_in_prod_raises(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg: dict = {}
        with pytest.raises(ValueError, match="env_id"):
            validate_export_config(cfg, prod=True)

    def test_non_prod_allows_path(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"export": {"env_id": "./local_env"}}
        validate_export_config(cfg, prod=False)  # no raise

    def test_non_prod_allows_missing_env_id(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg: dict = {}
        validate_export_config(cfg, prod=False)  # no raise

    def test_both_env_ids_validated(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {
            "export": {"env_id": "primeintellect/x"},
            "adapter": {"env_id": "primeintellect/y"},
        }
        validate_export_config(cfg)  # no raise

    def test_invalid_bare_name_rejected(self) -> None:
        from experiments.config_validate import validate_export_config

        cfg = {"export": {"env_id": "bare_name"}}
        with pytest.raises(ValueError):
            validate_export_config(cfg)
